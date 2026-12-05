/** Fail closed before/after publishing; never print the token or API body. */
export async function checkPrivacy({
  repository, ownerType, token, stage, request = fetch,
}: {
  repository: string; ownerType: string; token: string;
  stage: 'before' | 'after'; request?: typeof fetch;
}) {
  if (!/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(repository) || !token) throw Error('Missing package-check configuration');
  if (!['User', 'Organization'].includes(ownerType)) throw Error('Unsupported repository owner type');
  const [owner, name] = repository.toLowerCase().split('/');
  const scope = ownerType === 'Organization' ? 'orgs' : 'users';
  const response = await request(`https://api.github.com/${scope}/${owner}/packages/container/${encodeURIComponent(name)}`, {
    headers: { Authorization: `Bearer ${token}`, Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2026-03-10' },
    redirect: 'error', signal: AbortSignal.timeout(15000),
  });
  if (stage === 'before' && response.status === 404) {
    // GitHub documents first-published GHCR packages as private by default.
    console.log('No accessible existing package; first publication uses GitHub private default.');
    return;
  }
  if (!response.ok) throw Error(`Package visibility check unavailable (${response.status}); publication is blocked.`);
  const data = await response.json() as { visibility?: string };
  if (data.visibility !== 'private') throw Error('Package is not private; publication is blocked.');
  console.log(`Package visibility ${stage} publication: private.`);
}

if (import.meta.main) {
  const stage = process.argv[2];
  if (stage !== 'before' && stage !== 'after') throw Error('Expected before or after');
  await checkPrivacy({ repository: process.env.GITHUB_REPOSITORY ?? '', ownerType: process.env.REPOSITORY_OWNER_TYPE ?? '', token: process.env.GITHUB_TOKEN ?? '', stage });
}
