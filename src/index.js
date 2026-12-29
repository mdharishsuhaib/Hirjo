import { DurableObject } from "cloudflare:workers";

const PORT = 8080;
const INSTANCE_NAME = "hirjo";
const INACTIVITY_TIMEOUT_MS = 10 * 60 * 1000;
const READY_ATTEMPTS = 90;
const READY_WAIT_MS = 500;

export class HirjoContainer extends DurableObject {
	starting;

	constructor(ctx, env) {
		super(ctx, env);
		const container = ctx.container;
		if (container?.running) {
			void ctx.blockConcurrencyWhile(() =>
				container.setInactivityTimeout(INACTIVITY_TIMEOUT_MS),
			);
			this.observeExit();
		}
	}

	async fetch(request) {
		this.starting ??= this.startAndWaitForPort().finally(() => {
			this.starting = undefined;
		});
		await this.starting;

		const incoming = new URL(request.url);
		const forwardedUrl = new URL(request.url);
		forwardedUrl.protocol = "http:";
		forwardedUrl.host = "container";

		const headers = new Headers(request.headers);
		headers.delete("host");
		headers.set("X-Forwarded-Host", incoming.host);
		headers.set("X-Forwarded-Proto", incoming.protocol.replace(":", "") || "https");

		const init = {
			method: request.method,
			headers,
			redirect: "manual",
		};
		if (request.method !== "GET" && request.method !== "HEAD") {
			init.body = request.body;
		}
		return this.ctx.container.getTcpPort(PORT).fetch(new Request(forwardedUrl, init));
	}

	async startAndWaitForPort() {
		const container = this.ctx.container;
		if (!container.running) {
			const env = {
				HIRJO_BEHIND_PROXY: "1",
			};
			if (this.env.HIRJO_SESSION_SECRET) {
				env.HIRJO_SESSION_SECRET = this.env.HIRJO_SESSION_SECRET;
			}
			if (this.env.HIRJO_TRUSTED_HOSTS) {
				env.HIRJO_TRUSTED_HOSTS = this.env.HIRJO_TRUSTED_HOSTS;
			}
			container.start({
				image: container.images.base,
				instance: "standard-1",
				enableInternet: false,
				env,
			});
		}
		this.observeExit();
		await container.setInactivityTimeout(INACTIVITY_TIMEOUT_MS);

		const port = container.getTcpPort(PORT);
		let lastError;
		for (let attempt = 0; attempt < READY_ATTEMPTS; attempt++) {
			try {
				const response = await port.fetch("http://container/api/health", {
					signal: AbortSignal.timeout(2000),
				});
				await response.body?.cancel();
				if (response.ok) {
					return;
				}
				lastError = new Error(`Health check returned ${response.status}`);
			} catch (error) {
				lastError = error;
			}
			await scheduler.wait(READY_WAIT_MS);
		}
		throw new Error("Hirjo container did not become ready on port 8080", {
			cause: lastError,
		});
	}

	observeExit() {
		if (this.monitoring) {
			return;
		}
		this.monitoring = this.ctx.container
			.monitor()
			.then(() => console.log(JSON.stringify({ event: "hirjo_container_exited" })))
			.catch((error) =>
				console.error(
					JSON.stringify({
						event: "hirjo_container_failed",
						error: String(error),
					}),
				),
			)
			.finally(() => {
				this.monitoring = undefined;
			});
		this.ctx.waitUntil(this.monitoring);
	}
}

export default {
	async fetch(request, env) {
		try {
			return await env.HIRJO_CONTAINER.getByName(INSTANCE_NAME).fetch(request);
		} catch (error) {
			console.error(
				JSON.stringify({
					event: "hirjo_proxy_failed",
					error: String(error),
				}),
			);
			return Response.json(
				{ error: "The checker is starting. Try again in a moment." },
				{ status: 503 },
			);
		}
	},
};
