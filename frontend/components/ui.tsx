import type { ButtonHTMLAttributes } from "react";

export const BUTTON = {
    primary:
        "bg-okre-refurbished text-on-okre-refurbished hover:bg-primary-hover",
    secondary: "border border-hairline bg-input text-ink hover:bg-subtle",
    text: "text-muted hover:bg-subtle hover:text-ink",
};

export const BUTTON_BASE =
    "inline-flex items-center justify-center gap-gutter-sm rounded-control px-gutter-lg py-gutter-sm text-label-lg transition-colors duration-150 ease-out";

export const CARD = "rounded-surface border border-hairline bg-card p-card-pad shadow-card";

export const INPUT =
    "w-full rounded-control border border-hairline bg-input px-gutter-md py-gutter-sm text-body-md text-ink transition-colors duration-150 ease-out focus:border-ring aria-invalid:border-invalid";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
    kind?: keyof typeof BUTTON;
    busy?: boolean;
};

export function Button({ kind = "primary", busy = false, disabled, className = "", children, ...rest }: ButtonProps) {
    const state = busy ? "opacity-75 cursor-wait" : "disabled:opacity-45 disabled:cursor-not-allowed";
    return (
        <button
            type="button"
            {...rest}
            disabled={disabled || busy}
            aria-busy={busy || undefined}
            className={`${BUTTON_BASE} ${BUTTON[kind]} ${state} ${className}`}
        >
            {busy && <Spinner />}
            {children}
        </button>
    );
}

export function Spinner() {
    return (
        <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4 animate-spin">
            <circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" strokeOpacity="0.3" strokeWidth="3" />
            <path d="M21 12a9 9 0 0 0-9-9" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
        </svg>
    );
}

export function Alert({ id, children }: { id?: string; children: React.ReactNode }) {
    return (
        <p id={id} role="alert" className="rounded-control bg-coral-tint px-gutter-md py-gutter-sm text-body-sm text-alert-ink">
            {children}
        </p>
    );
}

export function Loading({ label }: { label: string }) {
    return (
        <p role="status" className="flex items-center gap-gutter-sm text-body-sm text-muted">
            <Spinner />
            {label}
        </p>
    );
}

export function BrandMark() {
    return (
        <span className="inline-flex items-center gap-gutter-sm text-title-md">
            <svg aria-hidden="true" viewBox="0 0 24 24" className="h-6 w-6 text-okre-coral">
                <circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" strokeWidth="2.5" />
                <circle cx="12" cy="12" r="4.5" fill="currentColor" />
            </svg>
            LazyTriage
        </span>
    );
}

export function PageTitle({ children }: { children: React.ReactNode }) {
    return <h1 className="font-display text-display-lg-mobile md:text-headline-lg">{children}</h1>;
}