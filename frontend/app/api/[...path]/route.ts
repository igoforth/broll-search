import { NextRequest, NextResponse } from "next/server";

export const maxDuration = 300;

const API_URL = process.env.API_URL || "http://localhost:8000";

const getBody = (request: NextRequest): Promise<BodyInit | null> => {
  if (request.method === "GET" || request.method === "HEAD") {
    return Promise.resolve(null);
  }
  const contentType = request.headers.get("content-type");
  // Read JSON body upfront to avoid ReadableStream consumption issues.
  // Keep streaming for large uploads (multipart).
  return contentType?.includes("application/json")
    ? request.text()
    : Promise.resolve(request.body);
};

const proxyRequest = (request: NextRequest, path: string) => {
  const url = `${API_URL}/${path}${request.nextUrl.search}`;
  const headers: HeadersInit = {};
  const contentType = request.headers.get("content-type");
  if (contentType) headers["content-type"] = contentType;
  const contentLength = request.headers.get("content-length");
  if (contentLength) headers["content-length"] = contentLength;

  return getBody(request)
    .then((body) => {
      const init: RequestInit = { method: request.method, headers, body };
      if (body instanceof ReadableStream) {
        // @ts-expect-error duplex is required for streaming request body
        init.duplex = "half";
      }
      return fetch(url, init);
    })
    .then((response) => {
      const responseHeaders = new Headers();
      response.headers.forEach((value, key) => {
        if (key.toLowerCase() !== "transfer-encoding") {
          responseHeaders.set(key, value);
        }
      });
      return new NextResponse(response.body, {
        status: response.status,
        headers: responseHeaders,
      });
    })
    .catch((error) => {
      console.error(`Proxy error for ${url}:`, error);
      return NextResponse.json(
        { detail: error instanceof Error ? error.message : "Proxy request failed" },
        { status: 502 },
      );
    });
};

type RouteContext = { params: Promise<{ path: string[] }> };

const handle = (request: NextRequest, { params }: RouteContext) =>
  params.then(({ path }) => proxyRequest(request, path.join("/")));

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const DELETE = handle;
export const PATCH = handle;
