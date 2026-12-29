"""CPU-sized Hugging Face fine-tuning and local inference."""

import math
import os
import random
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import average_precision_score
from transformers import BertForSequenceClassification, BertTokenizerFast

from .dataset import SEED, Ad
from .fetch import BASE, WEIGHTS_SHA, check

MAX_LENGTH = 64
TUNED_MAX_LENGTH = 256
BATCH = 16
TUNED_BATCH = 32


def load(path: Path):
    threads = min(4, max(1, os.cpu_count() or 2))
    torch.set_num_threads(threads)
    tokenizer = BertTokenizerFast.from_pretrained(path, local_files_only=True)
    model, info = BertForSequenceClassification.from_pretrained(
        path, local_files_only=True, use_safetensors=True, output_loading_info=True
    )
    if any(key.startswith("bert.encoder.") or key.startswith("bert.embeddings.")
           for key in info["missing_keys"]):
        raise ValueError("Missing pretrained BERT encoder weights")
    if path != BASE and info["missing_keys"]:
        raise ValueError("Incomplete fine-tuned model")
    return tokenizer, model


def batches(tokenizer, texts):
    for start in range(0, len(texts), BATCH):
        yield tokenizer(
            texts[start:start + BATCH], truncation=True, max_length=MAX_LENGTH,
            padding="max_length", return_tensors="pt",
        )


def _encode_head_tail(tokenizer, texts: list[str], max_length: int = TUNED_MAX_LENGTH) -> dict[str, torch.Tensor]:
    """Encode texts keeping both opening context and closing requirements (head + tail)."""
    body_budget = max_length - 2
    head_budget = body_budget // 2
    tail_budget = body_budget - head_budget
    cls_id = tokenizer.cls_token_id
    sep_id = tokenizer.sep_token_id
    pad_id = tokenizer.pad_token_id

    raw_ids = tokenizer(texts, add_special_tokens=False, truncation=False)["input_ids"]
    seq_ids: list[list[int]] = []
    max_seq = 2
    for ids in raw_ids:
        if len(ids) > body_budget:
            ids = ids[:head_budget] + ids[-tail_budget:]
        combined = [cls_id] + ids + [sep_id]
        seq_ids.append(combined)
        if len(combined) > max_seq:
            max_seq = len(combined)

    input_ids = torch.full((len(seq_ids), max_seq), pad_id, dtype=torch.long)
    attention_mask = torch.zeros((len(seq_ids), max_seq), dtype=torch.long)
    for row_idx, combined in enumerate(seq_ids):
        length = len(combined)
        input_ids[row_idx, :length] = torch.tensor(combined, dtype=torch.long)
        attention_mask[row_idx, :length] = 1
    return {"input_ids": input_ids, "attention_mask": attention_mask}


def head_tail_batches(tokenizer, texts: list[str], batch_size: int = TUNED_BATCH):
    for start in range(0, len(texts), batch_size):
        yield _encode_head_tail(tokenizer, texts[start:start + batch_size], TUNED_MAX_LENGTH)


def fit(rows: list[Ad], output: Path):
    check((BASE / "model.safetensors").read_bytes(), WEIGHTS_SHA)
    torch.manual_seed(SEED)
    rng = random.Random(SEED)
    tokenizer, model = load(BASE)
    model.bert.embeddings.requires_grad_(False)
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=1e-4)
    loss_fn = torch.nn.CrossEntropyLoss(weight=torch.tensor([1.0, 3.0]))
    positives = [a for a in rows if a.label]
    negatives = [a for a in rows if not a.label]
    for epoch in range(2):
        sampled = positives + rng.sample(negatives, 3 * len(positives))
        rng.shuffle(sampled)
        labels = torch.tensor([a.label for a in sampled])
        model.train()
        total = 0.0
        for i, batch in enumerate(batches(tokenizer, [a.text for a in sampled])):
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(**batch).logits, labels[i * BATCH:(i + 1) * BATCH])
            if not torch.isfinite(loss):
                raise ValueError("Non-finite training loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total += loss.item()
            if i % 50 == 0:
                print(f"epoch {epoch + 1}, batch {i + 1}, mean loss {total / (i + 1):.4f}", flush=True)
    model.save_pretrained(output, safe_serialization=True)
    tokenizer.save_pretrained(output)
    return tokenizer, model


def fit_tuned(rows: list[Ad], validation: list[Ad], output: Path):
    """Train head+tail unfrozen transformer with warmup-cosine schedule and validation AP selection."""
    check((BASE / "model.safetensors").read_bytes(), WEIGHTS_SHA)
    torch.manual_seed(SEED)
    rng = random.Random(SEED)
    tokenizer, model = load(BASE)

    embed_params = list(model.bert.embeddings.parameters())
    head_params = list(model.bert.encoder.parameters()) + list(model.bert.pooler.parameters()) + list(model.classifier.parameters())
    optimizer = torch.optim.AdamW(
        [
            {"params": embed_params, "lr": 6e-5, "weight_decay": 0.01},
            {"params": head_params, "lr": 2.5e-4, "weight_decay": 0.01},
        ]
    )

    positives = [a for a in rows if a.label]
    negatives = [a for a in rows if not a.label]
    neg_per_pos = min(6, len(negatives) // max(1, len(positives)))
    epochs = 5
    steps_per_epoch = math.ceil((len(positives) * (1 + neg_per_pos)) / TUNED_BATCH)
    total_steps = max(1, epochs * steps_per_epoch)
    warmup_steps = max(1, int(0.1 * total_steps))

    def lr_lambda(step: int) -> float:
        if step < warmup_steps:
            return float(step + 1) / float(warmup_steps)
        progress = float(step - warmup_steps) / float(max(1, total_steps - warmup_steps))
        return max(0.05, 0.5 * (1.0 + math.cos(math.pi * progress)))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)
    loss_fn = torch.nn.CrossEntropyLoss(weight=torch.tensor([1.0, 4.0]))

    val_texts = [a.text for a in validation]
    val_labels = np.array([a.label for a in validation])
    best_ap = -1.0
    best_state = None

    for epoch in range(epochs):
        sampled = positives + rng.sample(negatives, neg_per_pos * len(positives))
        rng.shuffle(sampled)
        labels = torch.tensor([a.label for a in sampled])
        model.train()
        total = 0.0
        for i, batch in enumerate(head_tail_batches(tokenizer, [a.text for a in sampled], TUNED_BATCH)):
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(**batch).logits, labels[i * TUNED_BATCH:(i + 1) * TUNED_BATCH])
            if not torch.isfinite(loss):
                raise ValueError("Non-finite training loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            total += loss.item()
        val_scores = predict_tuned((tokenizer, model), val_texts)
        val_ap = float(average_precision_score(val_labels, val_scores))
        print(
            f"bert_tuned epoch {epoch + 1}/{epochs}, train_loss={total / max(1, i + 1):.4f}, val_ap={val_ap:.4f}",
            flush=True,
        )
        if val_ap > best_ap:
            best_ap = val_ap
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)
    model.save_pretrained(output, safe_serialization=True)
    tokenizer.save_pretrained(output)
    return tokenizer, model


@torch.inference_mode()
def predict(bundle, texts: list[str]) -> list[float]:
    tokenizer, model = bundle
    model.eval()
    scores = []
    for batch in batches(tokenizer, texts):
        scores.extend(model(**batch).logits.softmax(dim=-1)[:, 1].tolist())
    return scores


@torch.inference_mode()
def predict_tuned(bundle, texts: list[str]) -> list[float]:
    tokenizer, model = bundle
    model.eval()
    scores = []
    for batch in head_tail_batches(tokenizer, texts, TUNED_BATCH):
        scores.extend(model(**batch).logits.softmax(dim=-1)[:, 1].tolist())
    return scores
