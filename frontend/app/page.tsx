import type { ReactNode } from "react";
import Link from "next/link";
import { GitHubIcon } from "@/components/icons";
import { BrandMark } from "@/components/ui";

const OLIVE_BUTTON =
    "inline-flex items-center justify-center gap-gutter-sm rounded-control bg-okre-refurbished px-gutter-lg py-gutter-sm font-label text-label-lg text-on-okre-refurbished transition-colors duration-150 ease-out hover:bg-okre-dark-brown";
const OUTLINE_BUTTON =
    "inline-flex items-center justify-center gap-gutter-sm rounded-control border border-border-hairline bg-surface-lowest px-gutter-lg py-gutter-sm font-label text-label-lg text-okre-dark-brown transition-colors duration-150 ease-out hover:bg-surface-subtle";
const NAV_LINK =
    "rounded-control font-label text-label-lg text-text-muted transition-colors duration-150 ease-out hover:text-okre-dark-brown";

function LineIcon({ children }: { children: ReactNode }) {
    return (
        <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-6 w-6 text-okre-refurbished"
        >
            {children}
        </svg>
    );
}

function GitHubMark() {
    return <GitHubIcon className="h-6 w-6 text-okre-refurbished" />;
}

function ConnectedNodes() {
    return (
        <LineIcon>
            <circle cx="6" cy="7" r="2.25" />
            <circle cx="18" cy="7" r="2.25" />
            <circle cx="12" cy="17" r="2.25" />
            <path d="M8.1 7.6 15.8 7" />
            <path d="M7.4 8.8 10.5 15.2" />
            <path d="M16.6 8.8 13.5 15.2" />
        </LineIcon>
    );
}

function StackedLayers() {
    return (
        <LineIcon>
            <path d="M12 3 3.5 8 12 13l8.5-5L12 3z" />
            <path d="m3.5 12 8.5 5 8.5-5" />
            <path d="m3.5 16 8.5 5 8.5-5" />
        </LineIcon>
    );
}

function CheckCircle() {
    return (
        <LineIcon>
            <circle cx="12" cy="12" r="8" />
            <path d="m8.5 12.2 2.4 2.4 4.6-5.2" />
        </LineIcon>
    );
}

function Target() {
    return (
        <LineIcon>
            <circle cx="12" cy="12" r="8" />
            <circle cx="12" cy="12" r="4" />
            <circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" />
        </LineIcon>
    );
}

function BarChart() {
    return (
        <LineIcon>
            <path d="M4 19h16" />
            <path d="M7 16V11" />
            <path d="M12 16V7" />
            <path d="M17 16v-3" />
        </LineIcon>
    );
}

function Person() {
    return (
        <LineIcon>
            <circle cx="12" cy="8" r="3" />
            <path d="M6.5 19c.9-2.8 2.8-4.2 5.5-4.2s4.6 1.4 5.5 4.2" />
        </LineIcon>
    );
}

function PlayTriangle() {
    return (
        <LineIcon>
            <path d="M9 7.5v9l8-4.5-8-4.5z" />
        </LineIcon>
    );
}

function Document() {
    return (
        <LineIcon>
            <path d="M7 3.5h7l4.5 4.5V20.5H7z" />
            <path d="M14 3.5v4.5h4.5" />
            <path d="M9.5 13h5" />
            <path d="M9.5 16.5h5" />
        </LineIcon>
    );
}

const STEPS = [
    {
        title: "Connect Repository",
        text: "Install lazybot on a GitHub repository you admin.",
        icon: <GitHubMark />,
    },
    {
        title: "Receive Issues",
        text: "Webhooks deliver new and updated issues as they arrive.",
        icon: <ConnectedNodes />,
    },
    {
        title: "Classify & Predict",
        text: "A local model predicts type, severity, and team.",
        icon: <StackedLayers />,
    },
    {
        title: "Triage & Route",
        text: "Uncertain issues go to review. Confident ones can be applied automatically.",
        icon: <CheckCircle />,
    },
];

const FEATURES = [
    {
        title: "Issue Classification",
        text: "Bug, Feature Request, Question, and Documentation.",
        icon: <Target />,
    },
    {
        title: "Severity & Confidence",
        text: "Each prediction includes a severity and a confidence score.",
        icon: <BarChart />,
    },
    {
        title: "Team Assignment",
        text: "Routes issues from file paths and the team mappings you set.",
        icon: <Person />,
    },
    {
        title: "Duplicate Detection",
        text: "Flags issues that look like ones already in the repository.",
        icon: <StackedLayers />,
    },
    {
        title: "Dry-run Mode",
        text: "Logs what lazybot would post, and leaves GitHub unchanged.",
        icon: <PlayTriangle />,
    },
    {
        title: "Reporting & Sync",
        text: "Sync a Google Sheet, or download an Excel report.",
        icon: <Document />,
    },
];

function DownArrow() {
    return (
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="h-4 w-4">
            <path d="M12 5v14" strokeLinecap="round" />
            <path d="m6 13 6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
    );
}

function StepArrow() {
    return (
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="h-5 w-5 text-okre-refurbished">
            <path d="M5 12h14" strokeLinecap="round" />
            <path d="m13 6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
    );
}

export default function LandingPage() {
    return (
        <div className="relative flex min-h-screen flex-col overflow-hidden bg-[#f6efe6]">
            <div aria-hidden="true" className="pointer-events-none absolute inset-0">
                <svg className="absolute -top-40 -left-32 h-[36rem] w-[40rem] blur-3xl" viewBox="0 0 200 200">
                    <path fill="#8d9470" fillOpacity="0.45" d="M46,-62C58,-52,65,-36,70,-19C75,-2,78,16,71,31C64,46,47,58,30,66C13,74,-5,78,-22,73C-39,68,-55,55,-64,39C-73,23,-75,4,-70,-13C-65,-30,-53,-45,-39,-56C-25,-67,-12,-74,3,-78C18,-82,34,-72,46,-62Z" transform="translate(100 100)" />
                </svg>
                <svg className="absolute top-16 -right-40 h-[34rem] w-[38rem] blur-3xl" viewBox="0 0 200 200">
                    <path fill="#b7c4a4" fillOpacity="0.7" d="M39,-55C52,-45,66,-36,71,-23C76,-10,73,7,66,22C59,37,48,50,34,58C20,66,4,69,-13,68C-30,67,-48,62,-59,50C-70,38,-74,20,-72,3C-70,-14,-62,-30,-50,-42C-38,-54,-22,-62,-6,-64C10,-66,26,-65,39,-55Z" transform="translate(100 100)" />
                </svg>
                <svg className="absolute top-[28rem] -left-24 h-[28rem] w-[32rem] blur-3xl" viewBox="0 0 200 200">
                    <path fill="#c5d0b2" fillOpacity="0.8" d="M42,-49C54,-40,63,-26,67,-10C71,6,70,24,61,38C52,52,36,62,19,67C2,72,-16,72,-31,65C-46,58,-58,44,-64,28C-70,12,-70,-6,-63,-21C-56,-36,-42,-48,-27,-56C-12,-64,4,-68,18,-65C32,-62,30,-58,42,-49Z" transform="translate(100 100)" />
                </svg>
                <svg className="absolute right-[-6rem] bottom-[-4rem] h-[32rem] w-[36rem] blur-3xl" viewBox="0 0 200 200">
                    <path fill="#9aa582" fillOpacity="0.4" d="M48,-58C61,-48,70,-32,73,-15C76,2,73,20,64,35C55,50,40,62,23,68C6,74,-13,74,-30,68C-47,62,-62,50,-69,34C-76,18,-75,-2,-68,-19C-61,-36,-48,-50,-33,-59C-18,-68,-2,-72,13,-70C28,-68,35,-68,48,-58Z" transform="translate(100 100)" />
                </svg>
                <svg className="absolute top-[46rem] left-1/3 h-[26rem] w-[30rem] blur-3xl" viewBox="0 0 200 200">
                    <path fill="#d5deC6" fillOpacity="0.9" d="M37,-46C49,-36,61,-26,66,-12C71,2,69,20,60,34C51,48,35,58,18,63C1,68,-17,68,-32,60C-47,52,-59,36,-64,19C-69,2,-67,-16,-58,-30C-49,-44,-33,-54,-17,-59C-1,-64,13,-64,25,-58C37,-52,25,-56,37,-46Z" transform="translate(100 100)" />
                </svg>
            </div>

            <header className="relative border-b border-border-hairline/80 bg-okre-cream/80">
                <div className="mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-gutter-md px-gutter-lg py-gutter-md md:h-16 md:px-page-margin">
                    <Link href="/" className="rounded-control">
                        <BrandMark />
                    </Link>
                    <nav aria-label="Site" className="flex flex-wrap items-center gap-gutter-md sm:gap-gutter-lg">
                        <a href="#how-it-works" className={NAV_LINK}>
                            How it works
                        </a>
                        <a href="#features" className={NAV_LINK}>
                            Features
                        </a>
                        <Link href="/login" className={OLIVE_BUTTON}>
                            Sign in
                        </Link>
                    </nav>
                </div>
            </header>

            <main className="relative flex-1">
                <section className="mx-auto grid max-w-[1200px] grid-cols-1 items-center gap-section-gap px-gutter-lg py-12 md:px-page-margin md:py-20 lg:grid-cols-12">
                    <div className="flex flex-col gap-gutter-lg lg:col-span-7">
                        <h1 className="max-w-[16ch] text-balance font-display text-[2.6rem] leading-[1.15] text-okre-dark-brown md:text-5xl md:leading-[1.12]">
                            Your personal GitHub issue triage <span className="italic text-okre-refurbished">assistant.</span>
                        </h1>
                        <p className="max-w-prose text-pretty font-body text-body-md text-text-muted">
                            Automatically classify, prioritize, and route GitHub issues using a machine learning model trained on ~1.3 million records.
                        </p>
                        <div className="flex flex-wrap items-center gap-gutter-md">
                            <Link href="/login" className={OLIVE_BUTTON}>
                                <GitHubIcon className="h-4 w-4" />
                                Continue with GitHub
                            </Link>
                            <a href="#how-it-works" className={OUTLINE_BUTTON}>
                                Learn more
                                <DownArrow />
                            </a>
                        </div>
                    </div>

                    <div className="lg:col-span-5">
                        <div className="relative mx-auto max-w-md rotate-2">
                            <span className="absolute -top-4 -right-3 z-10 flex h-12 w-12 items-center justify-center rounded-full border border-border-hairline bg-okre-cream text-okre-dark-brown shadow-card">
                                <GitHubIcon className="h-6 w-6" />
                            </span>
                            <article
                                aria-label="Sample GitHub issue"
                                className="flex flex-col gap-gutter-lg rounded-surface bg-okre-dark-brown p-card-pad text-on-okre-dark-brown shadow-hero"
                            >
                                <header className="flex items-center justify-between gap-gutter-md border-b border-okre-light-brown pb-gutter-md pr-8">
                                    <span className="font-mono text-mono-md text-okre-beige">lazydevs-in/lazytriage</span>
                                    <span className="inline-flex items-center rounded-full bg-okre-coral px-gutter-md py-gutter-xs font-label text-label-sm text-on-okre-coral">
                                        needs review
                                    </span>
                                </header>
                                <div className="flex flex-col gap-gutter-sm">
                                    <div className="flex items-center gap-gutter-sm">
                                        <span className="font-mono text-mono-md tabular-nums text-okre-cream/75">#412</span>
                                        <span className="inline-flex items-center rounded-full bg-okre-coral px-gutter-md py-gutter-xs font-label text-label-sm text-on-okre-coral">
                                            bug
                                        </span>
                                    </div>
                                    <h2 className="text-pretty font-headline text-headline-md text-okre-cream">
                                        Webhook retry ignores backoff header on 429
                                    </h2>
                                </div>
                                <div className="flex flex-col gap-gutter-xs">
                                    <div className="flex items-center justify-between">
                                        <span className="font-label text-label-sm text-okre-cream/80">Confidence</span>
                                        <span className="font-mono text-mono-md tabular-nums text-okre-coral">70%</span>
                                    </div>
                                    <div className="h-2 w-full overflow-hidden rounded-full bg-okre-light-brown" aria-hidden="true">
                                        <div className="h-full w-[70%] rounded-full bg-okre-coral" />
                                    </div>
                                </div>
                                <footer className="flex items-center justify-between gap-gutter-md border-t border-okre-light-brown pt-gutter-md">
                                    <span className="font-mono text-mono-md text-okre-cream/80">backend/* → backend</span>
                                    <span className="font-label text-label-sm text-okre-beige">Auto-classified</span>
                                </footer>
                            </article>
                        </div>
                    </div>
                </section>

                <section id="how-it-works" className="scroll-mt-8 mx-auto max-w-[1200px] px-gutter-lg pb-12 md:px-page-margin md:pb-16">
                    <h2 className="font-headline text-headline-lg text-okre-dark-brown">How It Works</h2>
                    <ol className="mt-gutter-lg flex flex-col gap-gutter-md lg:flex-row lg:items-stretch">
                        {STEPS.map((step, index) => (
                            <li key={step.title} className="flex flex-1 flex-col gap-gutter-md lg:flex-row lg:items-center">
                                <article className="flex h-full flex-1 flex-col gap-gutter-sm rounded-surface border border-border-hairline bg-[#fbf7f2] p-card-pad shadow-card">
                                    {step.icon}
                                    <h3 className="font-headline text-headline-md text-okre-dark-brown">{step.title}</h3>
                                    <p className="text-pretty font-body text-body-sm text-text-muted">{step.text}</p>
                                </article>
                                {index < STEPS.length - 1 && (
                                    <span className="flex justify-center lg:px-gutter-sm" aria-hidden="true">
                                        <span className="lg:hidden">
                                            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="h-5 w-5 rotate-90 text-okre-refurbished">
                                                <path d="M5 12h14" strokeLinecap="round" />
                                                <path d="m13 6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
                                            </svg>
                                        </span>
                                        <span className="hidden lg:block">
                                            <StepArrow />
                                        </span>
                                    </span>
                                )}
                            </li>
                        ))}
                    </ol>
                </section>

                <section id="features" className="scroll-mt-8 mx-auto max-w-[1200px] px-gutter-lg pb-16 md:px-page-margin">
                    <h2 className="font-headline text-headline-lg text-okre-dark-brown">Features</h2>
                    <ul className="mt-gutter-lg grid grid-cols-1 gap-gutter-lg sm:grid-cols-2 lg:grid-cols-3">
                        {FEATURES.map((feature) => (
                            <li
                                key={feature.title}
                                className="flex h-full flex-col gap-gutter-sm rounded-surface border border-border-hairline bg-[#fbf7f2] p-card-pad shadow-card"
                            >
                                {feature.icon}
                                <h3 className="font-headline text-headline-md text-okre-dark-brown">{feature.title}</h3>
                                <p className="text-pretty font-body text-body-sm text-text-muted">{feature.text}</p>
                            </li>
                        ))}
                    </ul>
                </section>
            </main>
        </div>
    );
}
