export function jsonError(
  code: string,
  message: string,
  status: number,
  extra: Record<string, unknown> = {},
): Response {
  return Response.json(
    {
      error: {
        code,
        message,
      },
      ...extra,
    },
    { status },
  );
}

