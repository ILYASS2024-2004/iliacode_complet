export type IdentitySession = {
  cookie: string;
  sessionId: string;
  role: "dev" | "testeur" | "stagiaire" | "admin";
};

export function extractCookie(response: Response): string {
  const raw = response.headers.get("set-cookie") ?? "";
  const match = /ilia_user=[^;]+/.exec(raw);
  if (!match) throw new Error("Missing ilia_user cookie in /api/identity response");
  return match[0];
}

export async function createIdentitySession(
  baseUrl: string,
  role: IdentitySession["role"] = "dev",
): Promise<IdentitySession> {
  const idResp = await fetch(`${baseUrl}/api/identity`, { method: "POST" });
  if (!idResp.ok) throw new Error(`identity failed: ${idResp.status}`);
  const cookie = extractCookie(idResp);

  const sessResp = await fetch(`${baseUrl}/api/sessions?role=${role}`, {
    method: "POST",
    headers: { Cookie: cookie },
  });
  if (!sessResp.ok) throw new Error(`session failed: ${sessResp.status}`);
  const data = (await sessResp.json()) as { id: string };
  return { cookie, sessionId: data.id, role };
}

