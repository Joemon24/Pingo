/** Download a pinned scanner and verify its release archive before extraction. */
import { chmodSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { spawnSync } from 'node:child_process';

const tools = {
  trivy: {
    repo: 'aquasecurity/trivy', version: '0.77.0',
    archives: {
      'linux-x64': ['trivy_0.77.0_Linux-64bit.tar.gz', 'c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6'],
      'linux-arm64': ['trivy_0.77.0_Linux-ARM64.tar.gz', 'fd74c0251b136a68532f1cdbe38c3a52c2da1b4f11b0b81f643babfbc36ca595'],
      'darwin-arm64': ['trivy_0.77.0_macOS-ARM64.tar.gz', '83a0ed9b360e31c07b9bdfed3dadea01136f83fbe3b7f6f57112b2aa033783c5'],
    },
  },
  gitleaks: {
    repo: 'gitleaks/gitleaks', version: '8.30.1',
    archives: {
      'linux-x64': ['gitleaks_8.30.1_linux_x64.tar.gz', '551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb'],
      'linux-arm64': ['gitleaks_8.30.1_linux_arm64.tar.gz', 'e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080'],
      'darwin-arm64': ['gitleaks_8.30.1_darwin_arm64.tar.gz', 'b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5'],
    },
  },
} as const;

export async function install(name: string, destination: string) {
  if (!Object.hasOwn(tools, name)) throw Error('Unknown CI tool');
  const tool = tools[name as keyof typeof tools];
  const platform = `${process.platform}-${process.arch}` as keyof typeof tool.archives;
  const entry = tool.archives[platform];
  if (!entry) throw Error('Unsupported scanner platform');
  const [archive, expected] = entry;
  const response = await fetch(`https://github.com/${tool.repo}/releases/download/v${tool.version}/${archive}`);
  if (!response.ok) throw Error(`Scanner download failed (${response.status})`);
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (new Bun.CryptoHasher('sha256').update(bytes).digest('hex') !== expected) throw Error('Scanner checksum mismatch');
  const directory = resolve(destination);
  mkdirSync(directory, { recursive: true });
  const path = resolve(directory, archive);
  writeFileSync(path, bytes);
  const result = spawnSync('tar', ['-xzf', path, '-C', directory, name], { stdio: 'inherit' });
  rmSync(path, { force: true });
  if (result.status !== 0) throw Error('Scanner extraction failed');
  chmodSync(resolve(directory, name), 0o755);
  console.log(`Installed ${name} ${tool.version}; SHA-256 verified.`);
}

if (import.meta.main) await install(process.argv[2], process.argv[3] ?? 'tools.tmp');
