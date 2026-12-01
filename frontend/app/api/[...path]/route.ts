import { NextRequest, NextResponse } from "next/server";
export const dynamic = "force-dynamic";

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  if (
    path.some(
      (segment) =>
        !/^[A-Za-z0-9._-]+$/.test(segment) ||
        segment === ".." ||
        segment === ".",
    )
  ) {
    return NextResponse.json({ detail: "Invalid API path" }, { status: 400 });
  }
  const origin = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
  const url = new URL("/api/" + path.map(encodeURIComponent).join("/"), origin);
  url.search = request.nextUrl.search;
  try {
    const response = await fetch(url, {
      method: request.method,
      cache: "no-store",
      redirect: "error",
      headers:
        request.method === "POST" ? { "Content-Type": "application/json" } : {},
      body: request.method === "POST" ? await request.text() : undefined,
      signal: AbortSignal.timeout(45000),
    });
    return new NextResponse(response.body, {
      status: response.status,
      headers: {
        "Content-Type":
          response.headers.get("Content-Type") ?? "application/octet-stream",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
      },
    });
  } catch {
    return NextResponse.json(
      { detail: "The research API is temporarily unavailable." },
      { status: 503 },
    );
  }
}
export { proxy as GET, proxy as POST };
