const ORIGIN = "https://mdharis.pythonanywhere.com";
const ORIGIN_HOST = "mdharis.pythonanywhere.com";

function rewriteToOrigin(value) {
  if (!value) {
    return value;
  }
  try {
    const url = new URL(value);
    return ORIGIN + url.pathname + url.search + url.hash;
  } catch {
    return ORIGIN;
  }
}

function rewriteFromOrigin(value, publicOrigin) {
  if (!value) {
    return value;
  }
  try {
    const url = new URL(value, ORIGIN);
    if (url.host === ORIGIN_HOST) {
      return publicOrigin + url.pathname + url.search + url.hash;
    }
  } catch {
    return value;
  }
  return value;
}

export default {
  async fetch(request) {
    const incoming = new URL(request.url);
    const target = new URL(incoming.pathname + incoming.search, ORIGIN);
    const headers = new Headers(request.headers);

    headers.delete("Host");
    headers.delete("X-Forwarded-Host");
    headers.delete("X-Forwarded-Proto");
    headers.delete("X-Forwarded-For");
    headers.delete("CF-Connecting-IP");
    headers.delete("CF-Ray");
    headers.delete("CF-Visitor");
    headers.delete("CF-IPCountry");

    if (headers.has("Origin")) {
      headers.set("Origin", ORIGIN);
    }
    if (headers.has("Referer")) {
      headers.set("Referer", rewriteToOrigin(headers.get("Referer")));
    }

    const init = {
      method: request.method,
      headers,
      redirect: "manual",
    };
    if (request.method !== "GET" && request.method !== "HEAD") {
      init.body = request.body;
    }

    let upstream;
    try {
      upstream = await fetch(target, init);
    } catch (error) {
      console.error(JSON.stringify({
        event: "hirjo_origin_unreachable",
        error: String(error),
      }));
      return Response.json(
        { error: "The checker is temporarily unavailable. Try again in a moment." },
        { status: 502 },
      );
    }

    const outHeaders = new Headers(upstream.headers);
    if (outHeaders.has("Location")) {
      outHeaders.set("Location", rewriteFromOrigin(outHeaders.get("Location"), incoming.origin));
    }

    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: outHeaders,
    });
  },
};
