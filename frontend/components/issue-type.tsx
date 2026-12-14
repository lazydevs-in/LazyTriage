const TYPES: Record<string, { label: string; chip: string; bar: string }> = {
    bug: { label: "bug", chip: "bg-coral-tint text-on-coral-tint", bar: "bg-okre-coral" },
    docs: { label: "docs", chip: "bg-blue-tint text-on-blue-tint", bar: "bg-docs-bar" },
    feature_request: {
        label: "feature request",
        chip: "bg-refurbished-tint text-on-refurbished-tint",
        bar: "bg-okre-refurbished",
    },
    question: { label: "question", chip: "bg-hospitality-tint text-on-hospitality-tint", bar: "bg-okre-hospitality" },
};

const UNKNOWN = { chip: "bg-subtle text-ink", bar: "bg-muted" };

export const CHIP = "inline-flex items-center rounded-full border border-chip-edge px-gutter-md py-gutter-xs text-label-sm";

export function typeLabel(type: string | null): string {
    if (!type) return "unknown";
    return TYPES[type]?.label ?? type.replaceAll("_", " ");
}

export function typeBar(type: string): string {
    return TYPES[type]?.bar ?? UNKNOWN.bar;
}

export function TypeChip({ type }: { type: string | null }) {
    const chip = (type && TYPES[type]?.chip) || UNKNOWN.chip;
    return <span className={`${CHIP} ${chip}`}>{typeLabel(type)}</span>;
}