/**
 * Catalog URLs come from crawled, third-party metadata. Only http(s) links are rendered as hrefs;
 * anything else (javascript:, data:, relative junk) becomes an empty string so no link is drawn.
 */
export function safeHttpUrl(raw: string | undefined | null): string {
  if (!raw) return '';
  let trimmed = raw.trim();
  if (!trimmed || trimmed.startsWith('//') || /[\s"'`{}\[\]\\\x00-\x1f\x7f]/.test(trimmed)) {
    return '';
  }
  trimmed = trimmed.replace(/[),.;]+$/, '');
  const candidate = /^[a-z][a-z0-9+.-]*:/i.test(trimmed) ? trimmed : `https://${trimmed.replace(/^\/+/, '')}`;
  try {
    const u = new URL(candidate);
    if (u.protocol !== 'https:' && u.protocol !== 'http:') return '';
    if (u.username || u.password) return '';
    const host = u.hostname.toLowerCase();
    if (!host || /[<>]/.test(host) || (!host.includes('.') && host !== 'localhost')) return '';
    return u.href;
  } catch {
    return '';
  }
}

const DISALLOWED_URL_CHARS = /[\s"'`{}\[\]\\\x00-\x1f\x7f]/;

/**
 * Fast startup-time URL check for catalog hydration. Accepts trimmed http(s):// strings
 * without disallowed characters directly (avoiding `new URL()`), and falls back to
 * `safeHttpUrl` only when a non-empty string fails the fast check.
 * Output boundaries (render, export, telemetry) still enforce full `safeHttpUrl` validation.
 */
export function fastHttpUrl(raw: string | undefined | null): string {
  if (!raw) return '';
  const trimmed = raw.trim();
  if (!trimmed) return '';
  if (
    ((trimmed.startsWith('https://') && trimmed.length > 8) ||
      (trimmed.startsWith('http://') && trimmed.length > 7)) &&
    !DISALLOWED_URL_CHARS.test(trimmed)
  ) {
    return trimmed;
  }
  return safeHttpUrl(trimmed);
}

const INSTALL_CMD_CTRL_RE = /[\x00-\x1f\x7f]/;
const INSTALL_CMD_SHELL_META_RE = /[;&|`$><\\]/;
const INSTALL_CMD_EXACT_TEMPLATES: readonly RegExp[] = [
  /^julia -e 'using Pkg; Pkg\.add\("[A-Za-z][A-Za-z0-9_.-]*"\)'$/,
  /^using Pkg; Pkg\.add\("[A-Za-z][A-Za-z0-9_.-]*"\)$/,
  /^PackageManager: InstallPackage\("[A-Za-z0-9_.-]+"\);$/,
  /^isabelle build -d '\$AFP' [A-Za-z0-9_.-]+$/,
];
const INSTALL_CMD_GIT_CLONE_RE =
  /^git clone https:\/\/[A-Za-z0-9.-]+(?::\d+)?\/[A-Za-z0-9._~/%+-]+(?: --recursive)?$/;
const SAFE_GIT_CLONE_URL_RE =
  /^https:\/\/[A-Za-z0-9.-]+(?::\d+)?\/[A-Za-z0-9._~/%+-]+$/;
const INSTALL_CMD_SAFE_PREFIXES: readonly string[] = [
  'pip install ',
  'pip3 install ',
  'conda install ',
  'spack install ',
  'sudo apt install ',
  'apt-get install ',
  'apt install ',
  'cargo add ',
  'cargo install ',
  'npm install ',
  'go get ',
  'gem install ',
  'cabal install ',
  'dotnet add package ',
  'Install-Package ',
  'ssc install ',
  'opam install ',
  'pkg install ',
  'hf download ',
  'huggingface-cli download ',
  'nextflow run ',
  'shed-tools install ',
  'curl -O https://',
  'darcs get https://',
  'darcs get http://',
  'install.packages(',
  'BiocManager::install(',
  '] add ',
  'Pkg.add(',
  "implementation '",
  'implementation "',
  'require "',
  'needsPackage "',
  'DOI:',
  'Cite: https://',
  'Download from https://',
  'Download from http://',
  'Install from ',
  'Add-On Explorer',
  'See https://',
];

/**
 * Validate a Git clone target URL: must be a strict HTTPS URL with a dotted host,
 * no credentials, and no control characters, whitespace, quotes, or shell metacharacters.
 */
export function safeGitCloneUrl(raw: string | undefined | null): string {
  if (!raw) return '';
  if (INSTALL_CMD_CTRL_RE.test(raw)) return '';
  const trimmed = raw.trim().replace(/\/+$/, '');
  if (!trimmed || trimmed.length > 130) return '';
  if (!SAFE_GIT_CLONE_URL_RE.test(trimmed)) return '';
  try {
    const u = new URL(trimmed);
    if (u.protocol !== 'https:') return '';
    if (u.username || u.password) return '';
    const host = u.hostname.toLowerCase();
    if (!host || !host.includes('.')) return '';
    return trimmed.endsWith('.git') ? trimmed : `${trimmed}.git`;
  } catch {
    return '';
  }
}

/**
 * Validate and sanitize an install command string against hidden clipboard shell injection.
 * Rejects ASCII control characters (including CR/LF), disallowed shell metacharacters,
 * and strings outside the known safe command prefix / template allowlist.
 */
export function safeInstallCmd(raw: string | undefined | null): string {
  if (!raw) return '';
  if (INSTALL_CMD_CTRL_RE.test(raw)) return '';
  const s = raw.trim();
  if (!s || s.length > 140) return '';
  for (const pat of INSTALL_CMD_EXACT_TEMPLATES) {
    if (pat.test(s)) return s;
  }
  if (INSTALL_CMD_SHELL_META_RE.test(s)) return '';
  if (s.startsWith('git clone ')) {
    return INSTALL_CMD_GIT_CLONE_RE.test(s) ? s : '';
  }
  if (INSTALL_CMD_SAFE_PREFIXES.some((prefix) => s.startsWith(prefix))) {
    return s;
  }
  return '';
}
