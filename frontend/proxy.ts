import type { NextRequest } from "next/server";
import { auth } from "@/lib/auth/server";

const handle = auth.middleware({
    loginUrl: "/login",
    publicRoutes: [
        "/",
        "/overview",
        "/login",
        "/signup",
        "/install",
        "/setup",
        "/review",
        "/repos",
        "/models",
        "/activity",
        "/api",
    ],
});

export function proxy(request: NextRequest) {
    return handle(request);
}

export const config = {
    matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\..*).*)"],
};
