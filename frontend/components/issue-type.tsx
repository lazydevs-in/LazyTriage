// One place that decides how each issue type looks (chip colour + bar colour).
const TYPES: Record<string, { label: string; chip: string; bar: string }> = {
    bug: { label: "bug", chip: "bg-coral-tint text-on-coral-tint", bar: "bg-okre-coral" },
    docs: { label: "docs", chip: "bg-okre-blue text-on-okre-blue", bar: "bg-okre-blue" },
    feature_request: {
        label: "feature request",
        chip: "bg-refurbished-tint text-on-refurbished-tint",
        bar: "bg-okre-refurbished",
    },
    question: {
        label: "question",
        chip: "bg-hospitality-tint text-on-hospitality-tint",
        bar: "bg-okre-hospitality",
    },
};

const UNKNOWN = { chip: "bg-surface-subtle text-okre-dark-brown", bar: "bg-okre-light-brown" };

export const CHIP =
    "inline-flex items-center whitespace-nowrap rounded-full px-gutter-md py-gutter-xs font-label text-label-sm";

export function typeLabel(type: string | null): string {
    if (!type) return "unknown";
    return TYPES[type]?.label ?? type.replaceAll("_", " ");
}

export function typeBar(type: string): string {
    return TYPES[type]?.bar ?? UNKNOWN.bar;
}

export function typeChip(type: string | null): string {
    return (type && TYPES[type]?.chip) || UNKNOWN.chip;
}

export function TypeChip({ type }: { type: string | null }) {
    return <span className={`${CHIP} ${typeChip(type)}`}>{typeLabel(type)}</span>;
}
