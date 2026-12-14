import { CHIP, typeLabel } from "@/components/issue-type";

export type ActivityEvent = {
    id: number;
    repo: string;
    issue_number: number | null;
    kind: string;
    detail: Record<string, unknown>;
    created_at: string;
};

export type ActivityPage = { events: ActivityEvent[]; next_before_id: number | null };

const KIND_STYLE: Record<string, string> = {
    triaged: "bg-hospitality-tint text-on-hospitality-tint",
    dry_run: "bg-okre-beige text-on-okre-beige",
    applied: "bg-refurbished-tint text-on-refurbished-tint",
    github_error: "bg-error text-on-error",
};

export function when(iso: string): string {
    return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function KindChip({ kind }: { kind: string }) {
    return <span className={`${CHIP} ${KIND_STYLE[kind] ?? "bg-subtle text-ink"}`}>{kind.replaceAll("_", " ")}</span>;
}

function text(value: unknown): string {
    return Array.isArray(value) ? value.join(", ") : String(value ?? "");
}

export function describe(e: ActivityEvent): string {
    const d = e.detail;
    switch (e.kind) {
        case "triaged": {
            const pct = typeof d.type_conf === "number" ? ` ${Math.round(d.type_conf * 100)}%` : "";
            return `${typeLabel(text(d.type))}${pct}${d.needs_review ? " · needs review" : ""}`;
        }
        case "dry_run":
            return `would add ${text(d.labels)}${d.comment ? " + comment" : ""}`;
        case "applied":
            return `added ${text(d.labels)}${d.commented ? " + comment" : ""}`;
        case "github_error":
            return `${text(d.error)}${d.status ? ` (HTTP ${text(d.status)})` : ""}`;
        case "reviewed":
            return `${typeLabel(text(d.predicted))} → ${typeLabel(text(d.type))} by ${text(d.by)}`;
        case "settings_changed":
            return `${text(d.fields)} by ${text(d.by)}`;
        case "skipped":
            return text(d.reason);
        default:
            return d.label ? text(d.label) : "";
    }
}

export function ActivityRow({ event }: { event: ActivityEvent }) {
    return (
        <li className="flex flex-wrap items-center gap-x-gutter-md gap-y-gutter-xs border-b border-hairline py-gutter-md last:border-b-0">
            <time dateTime={event.created_at} className="w-40 shrink-0 font-mono text-mono-md text-muted tabular-nums">
                {when(event.created_at)}
            </time>
            <KindChip kind={event.kind} />
            <span className="font-mono text-mono-md">
                {event.repo}
                {event.issue_number !== null && (
                    <>
                        {" "}
                        <a
                            href={`https://github.com/${event.repo}/issues/${event.issue_number}`}
                            target="_blank"
                            rel="noreferrer"
                            className="rounded-control underline-offset-2 hover:underline"
                        >
                            #{event.issue_number}
                        </a>
                    </>
                )}
            </span>
            <span className="text-body-sm text-muted">{describe(event)}</span>
        </li>
    );
}