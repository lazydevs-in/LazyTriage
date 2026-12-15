export class ApiError extends Error {
    constructor(
        public status: number,
        message: string,
    ) {
        super(message);
    }
}

function detailOf(body: unknown, status: number): string {
    const detail = (body as { detail?: unknown } | null)?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail))
        return detail.map((d) => d?.msg ?? "invalid value").join("; ");
    return `Request failed (${status})`;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
    const res = await fetch(path, {
        ...init,
        headers: init.body ? { "Content-Type": "application/json" } : undefined,
        cache: "no-store",
    });
    const isJson = res.headers.get("content-type")?.includes("application/json");
    const body = isJson ? await res.json() : null;
    if (res.status === 401) {
        await fetch("/api/auth/sign-out", { method: "POST" });
        window.location.assign("/login");
    }
    if (!res.ok) throw new ApiError(res.status, detailOf(body, res.status));
    return body as T;
}

export function repoPath(repo: string): string {
    return repo.split("/").map(encodeURIComponent).join("/");
}
