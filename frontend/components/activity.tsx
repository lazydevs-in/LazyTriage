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

/* ---------- date helpers ---------- */

export function when(iso: string): string {
    return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

// "14:32" (24-hour, like the design)
export function clock(iso: string): string {
    return new Date(iso).toLocaleTimeString(undefined, {
        hour: "2-digit",
        minute: "2-digit",
        hourCycle: "h23",
    });
}

// "2026-11-18"
export function isoDay(iso: string): string {
    return new Date(iso).toLocaleDateString("en-CA");
}

// "Nov 18" for events that are not from today, otherwise null
function otherDay(iso: string): string | null {
    const date = new Date(iso);
    if (date.toDateString() === new Date().toDateString()) return null;
    return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

/* ---------- pieces ---------- */

export function KindChip({ kind }: { kind: string }) {
    return (
        <span className={`${CHIP} ${KIND_STYLE[kind] ?? "bg-surface-subtle text-okre-dark-brown"}`}>
            {kind}
        </span>
    );
}

function text(value: unknown): string {
    return Array.isArray(value) ? value.join(", ") : String(value ?? "");
}

export function describe(e: ActivityEvent): string {
    const d = e.detail;
    switch (e.kind) {
        case "triaged": {
            const conf = typeof d.type_conf === "number" ? ` (${d.type_conf.toFixed(2)})` : "";
            return `classified as ${typeLabel(text(d.type))}${conf}${d.needs_review ? ", needs review" : ""}`;
        }
        case "dry_run":
            return `would add ${text(d.labels)}${d.comment ? " + comment" : ""}, skipped GitHub write`;
        case "applied":
            return `added ${text(d.labels)}${d.commented ? " + comment" : ""}`;
        case "github_error":
            return `${text(d.error)}${d.status ? ` (HTTP ${text(d.status)})` : ""}`;
        case "reviewed":
            return d.predicted === d.type
                ? `confirmed ${typeLabel(text(d.type))} by ${text(d.by)}`
                : `${typeLabel(text(d.predicted))} changed to ${typeLabel(text(d.type))} by ${text(d.by)}`;
        case "settings_changed":
            return `${text(d.fields)} updated by ${text(d.by)}`;
        case "skipped":
            return text(d.reason);
        default:
            return d.label ? text(d.label) : "";
    }
}

function IssueRef({ event }: { event: ActivityEvent }) {
    return (
        <span className="font-mono text-mono-md text-okre-dark-brown">
            {event.repo}
            {event.issue_number !== null && (
                <>
                    {" "}
                    <a
                        href={`https://github.com/${event.repo}/issues/${event.issue_number}`}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-control tabular-nums underline-offset-2 hover:underline"
                    >
                        #{event.issue_number}
                    </a>
                </>
            )}
        </span>
    );
}

function Stamp({ iso, className }: { iso: string; className: string }) {
    const day = otherDay(iso);
    return (
        <time dateTime={iso} title={when(iso)} className={className}>
            {clock(iso)}
            {day && <span className="block font-label text-label-sm text-text-muted">{day}</span>}
        </time>
    );
}

// Full row used on the Activity page
export function ActivityRow({ event }: { event: ActivityEvent }) {
    return (
        <li className="flex flex-wrap items-center gap-gutter-md px-card-pad py-gutter-lg">
            <Stamp iso={event.created_at} className="w-16 shrink-0 font-mono text-mono-md tabular-nums text-text-muted" />
            <KindChip kind={event.kind} />
            <IssueRef event={event} />
            <span className="font-body text-body-sm text-text-muted">{describe(event)}</span>
        </li>
    );
}

// Short two-line row used in the Overview "Recent activity" card
export function ActivityCompactRow({ event }: { event: ActivityEvent }) {
    return (
        <li className="flex items-baseline justify-between gap-gutter-md py-gutter-md first:pt-0 last:pb-0">
            <div className="flex min-w-0 flex-col gap-gutter-xs">
                <IssueRef event={event} />
                <span className="text-pretty font-body text-body-sm text-text-muted">
                    {event.kind.replaceAll("_", " ")}: {describe(event)}
                </span>
            </div>
            <Stamp iso={event.created_at} className="shrink-0 text-right font-mono text-mono-md tabular-nums text-text-muted" />
        </li>
    );
}
