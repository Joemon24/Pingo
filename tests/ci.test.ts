import { expect, test } from 'bun:test';
import { readFileSync } from 'node:fs';
import { checkPrivacy } from '../scripts/package-privacy';

const workflow = Bun.YAML.parse(readFileSync(new URL('../.github/workflows/checks.yml', import.meta.url), 'utf8')) as any;

test('only the branch-restricted publish job receives package write permission', () => {
  expect(workflow.permissions).toEqual({ contents: 'read' });
  expect(workflow.on.pull_request_target).toBeUndefined();
  expect(workflow.jobs.publish.permissions).toEqual({ contents: 'read', packages: 'write' });
  for (const [name, job] of Object.entries(workflow.jobs) as [string, any][]) {
    if (name !== 'publish') expect(job.permissions).toBeUndefined();
    for (const step of job.steps) if (step.uses) expect(step.uses).toMatch(/@[0-9a-f]{40}$/);
  }
  expect(workflow.jobs.publish.if.replace(/\s+/g, ' ').trim()).toBe(
    "github.event_name == 'push' && github.repository == 'Joemon24/Pingo' && (github.ref == 'refs/heads/deployment' || github.ref == 'refs/heads/main')",
  );
});
test('test and history checks gate the same archived image through scan and publish', () => {
  expect(workflow.jobs.build.needs).toEqual(['test', 'gitleaks']);
  expect(workflow.jobs.scan.needs).toBe('build');
  expect(workflow.jobs.publish.needs).toEqual(['build', 'scan']);
  for (const name of ['scan', 'publish']) {
    const download = workflow.jobs[name].steps.find((step: any) => step.uses?.startsWith('actions/download-artifact@'));
    expect(download.with['artifact-ids']).toBe('${{ needs.build.outputs.artifact-id }}');
  }
  const commands = workflow.jobs.publish.steps.map((step: any) => step.run ?? '').join('\n');
  expect(commands).not.toMatch(/docker\s+(?:build|buildx)/);
  expect(commands).toContain('docker push "$target"');
  expect(commands).not.toContain(':latest');
});
test('service container matches the disposable fixture contract', () => {
  const postgres = workflow.jobs.test.services.postgres;
  expect(postgres.env.POSTGRES_DB).toBe('pingo_ci_test');
  expect(postgres.ports).toEqual(['127.0.0.1:5432:5432']);
  expect(postgres.options).toContain('--label pingo.test=ci-postgres');
  expect(postgres.options).toContain('--tmpfs /var/lib/postgresql/data:rw');
  expect(postgres.image).toMatch(/@sha256:[0-9a-f]{64}$/);
});
test('Dockerfile inputs are pinned and image scan retains all findings before gating', () => {
  const dockerfile = readFileSync(new URL('../Dockerfile', import.meta.url), 'utf8');
  for (const line of dockerfile.split('\n')) {
    if (/^FROM /.test(line) || /^COPY --from=ghcr/.test(line)) expect(line).toMatch(/@sha256:[0-9a-f]{64}/);
  }
  const scans = workflow.jobs.scan.steps.filter((step: any) => step.run?.includes('trivy" image'));
  expect(scans.length).toBe(2);
  expect(scans[0].run).not.toContain('--ignore-unfixed');
  expect(scans[1].run).toContain('--severity HIGH,CRITICAL');
  expect(scans[1].run).toContain('--exit-code 1');
});

function request(status: number, visibility?: string) {
  return (async () => new Response(JSON.stringify({ visibility }), { status })) as typeof fetch;
}
const config = { repository: 'Joemon24/Pingo', ownerType: 'User', token: 'test-fixture' };

test('private package can pass both checks', async () => {
  for (const stage of ['before', 'after'] as const) await checkPrivacy({ ...config, stage, request: request(200, 'private') });
});
test('public or internal package is refused before pushing', async () => {
  for (const visibility of ['public', 'internal']) await expect(checkPrivacy({ ...config, stage: 'before', request: request(200, visibility) })).rejects.toThrow('not private');
});
test('404 is allowed only for initial creation, never post-publication', async () => {
  await checkPrivacy({ ...config, stage: 'before', request: request(404) });
  await expect(checkPrivacy({ ...config, stage: 'after', request: request(404) })).rejects.toThrow('unavailable');
});
test('API failures and missing visibility fail closed', async () => {
  for (const status of [401, 403, 500]) await expect(checkPrivacy({ ...config, stage: 'before', request: request(status) })).rejects.toThrow('unavailable');
  await expect(checkPrivacy({ ...config, stage: 'before', request: request(200) })).rejects.toThrow('not private');
});
test('token stays in a header, never the URL', async () => {
  const fake = (async (url, init) => {
    expect(String(url)).toBe('https://api.github.com/users/joemon24/packages/container/pingo');
    expect((init?.headers as Record<string, string>).Authorization).toBe('Bearer test-fixture');
    expect(init?.redirect).toBe('error');
    return new Response('{"visibility":"private"}');
  }) as typeof fetch;
  await checkPrivacy({ ...config, stage: 'before', request: fake });
});
