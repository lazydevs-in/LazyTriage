import type { ButtonHTMLAttributes, ReactNode } from "react";
import { LogoIcon } from "@/components/icons";

/* ---------- shared class strings (so every page looks the same) ---------- */

export const BUTTON = {
    primary: "bg-okre-refurbished text-on-okre-refurbished hover:bg-okre-dark-brown",
    secondary:
        "border border-border-hairline bg-surface-lowest text-okre-dark-brown hover:bg-surface-subtle",
    text: "text-text-muted hover:bg-surface-subtle hover:text-okre-dark-brown",
};

export const BUTTON_BASE =
    "inline-flex items-center justify-center gap-gutter-sm rounded-control px-gutter-lg py-gutter-sm font-label text-label-lg transition-colors duration-150 ease-out";

// A smaller button for table rows and inline actions
export const BUTTON_SMALL = "px-gutter-md py-gutter-xs text-label-sm";

export const CARD =
    "rounded-surface border border-border-hairline bg-surface-lowest p-card-pad shadow-card";

export const INPUT =
    "w-full rounded-control border border-border-hairline bg-surface-lowest px-gutter-md py-gutter-sm font-body text-body-md text-okre-dark-brown transition-colors duration-150 ease-out focus:border-okre-refurbished aria-invalid:border-error disabled:cursor-not-allowed disabled:opacity-60";

export const SELECT =
    "rounded-control border border-border-hairline bg-surface-lowest px-gutter-md py-gutter-xs font-body text-body-sm text-okre-dark-brown transition-colors duration-150 ease-out focus:border-okre-refurbished disabled:cursor-not-allowed disabled:opacity-60";

/* ---------- components ---------- */

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
    kind?: keyof typeof BUTTON;
    busy?: boolean;
};

export function Button({
    kind = "primary",
    busy = false,
    disabled,
    className = "",
    children,
    ...rest
}: ButtonProps) {
    const state = busy ? "cursor-wait opacity-75" : "disabled:cursor-not-allowed disabled:opacity-45";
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

export function Spinner({ className = "h-4 w-4" }: { className?: string }) {
    return (
        <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            className={`animate-spin ${className}`}
        >
            <path d="M21 12a9 9 0 1 1-6.219-8.56" />
        </svg>
    );
}

export function Alert({ id, children }: { id?: string; children: ReactNode }) {
    return (
        <p
            id={id}
            role="alert"
            className="rounded-control bg-coral-tint px-gutter-md py-gutter-sm font-body text-body-sm text-error"
        >
            {children}
        </p>
    );
}

export function Loading({ label }: { label: string }) {
    return (
        <p role="status" className="flex items-center gap-gutter-sm font-body text-body-sm text-text-muted">
            <Spinner />
            {label}
        </p>
    );
}

export function BrandMark({ className = "text-okre-dark-brown" }: { className?: string }) {
    return (
        <span className={`inline-flex items-center gap-gutter-sm font-title text-title-md ${className}`}>
            <LogoIcon className="h-5 w-5 text-okre-coral" />
            LazyTriage
        </span>
    );
}

export function PageTitle({ children }: { children: ReactNode }) {
    return (
        <h1 className="text-balance font-display text-display-lg-mobile text-okre-dark-brown md:font-headline md:text-headline-lg">
            {children}
        </h1>
    );
}
