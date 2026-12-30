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
const SAFE_GIT_CLONE_URL_RE =
  /^https:\/\/[A-Za-z0-9.-]+(?::\d+)?\/[A-Za-z0-9._~/%+-]+$/;
const INSTALL_CMD_PATTERNS: readonly RegExp[] = [
  // Python (pip / pip3)
  /^pip3? install [A-Za-z0-9][A-Za-z0-9._-]*(?: [A-Za-z0-9][A-Za-z0-9._-]*)?(?: --index-url https:\/\/pypi\.org\/simple)?$/,
  /^pip3? install -i https:\/\/pypi\.anaconda\.org\/[A-Za-z0-9][A-Za-z0-9._-]*\/simple [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^pip install (?:lhapdf \(or build from source\)|pyhepmc \(Python\) or build from source)$/,
  // Non-executable citations & references
  /^Cite: https:\/\/[A-Za-z0-9][A-Za-z0-9.-]*(?::\d+)?(?:\/[A-Za-z0-9._~/%+:,@()=#?-]*)?$/,
  // Conda
  /^conda install(?: -c [A-Za-z0-9][A-Za-z0-9._-]*)? [A-Za-z0-9][A-Za-z0-9._-]*$/,
  // R (CRAN, r-universe, Bioconductor)
  /^install\.packages\("[A-Za-z][A-Za-z0-9_.-]*"\)$/,
  /^install\.packages\("[A-Za-z][A-Za-z0-9_.-]*", repos = c\("https:\/\/[A-Za-z0-9-]+\.r-universe\.dev", "https:\/\/cloud\.r-project\.org"\)\)$/,
  /^BiocManager::install\("[A-Za-z][A-Za-z0-9_.-]*"\)$/,
  // JavaScript / npm
  /^npm install (?:@[A-Za-z0-9._-]+\/)?[A-Za-z0-9][A-Za-z0-9._-]*$/,
  // DOI
  /^DOI: 10\.\d{4,9}\/[A-Za-z0-9._()/:+-]+$/,
  // Hugging Face CLI
  /^hf download [A-Za-z0-9][A-Za-z0-9._-]*\/[A-Za-z0-9._-]+(?: --repo-type (?:dataset|model|space)| --repo-(?:t|ty|typ|type|type d|type da|type dat|type data|type datas))?$/,
  /^huggingface-cli download (?:[A-Za-z0-9][A-Za-z0-9._-]*\/[A-Za-z0-9._-]+(?: --repo-type (?:dataset|model|space))?|--repo-type (?:dataset|model|space) [A-Za-z0-9][A-Za-z0-9._-]*\/[A-Za-z0-9._-]+)$/,
  // Non-executable download / install hints
  /^Download from https?:\/\/[A-Za-z0-9][A-Za-z0-9.-]*(?::\d+)?(?:\/[A-Za-z0-9._~/%+:,@()=#?-]*)?(?: \((?:or )?pip install [A-Za-z0-9][A-Za-z0-9._-]*\))?$/,
  /^Install from the Galaxy ToolShed: [A-Za-z0-9][A-Za-z0-9._-]*\/[A-Za-z0-9._-]+$/,
  /^Install from MATLAB File Exchange #\d+ \([A-Za-z0-9 ._+/'-]+\)$/,
  /^Install from your distribution(?: or https:\/\/[A-Za-z0-9][A-Za-z0-9.-]*\/[A-Za-z0-9._/-]*)?$/,
  /^Add-On Explorer in MATLAB, or download from File Exchange$/,
  /^See https:\/\/[A-Za-z0-9][A-Za-z0-9.-]*(?::\d+)?(?:\/[A-Za-z0-9._~/%+:,@()=#?-]*)?(?: \((?:or )?pip install [A-Za-z0-9][A-Za-z0-9._-]*\))?$/,
  // Git clone
  /^git clone https:\/\/[A-Za-z0-9][A-Za-z0-9.-]*(?::\d+)?\/[A-Za-z0-9._~/%+-]+(?: --recursive)?$/,
  // Rust / Spack / APT
  /^cargo (?:add|install) [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^spack install [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^(?:sudo )?apt(?:-get)? install [A-Za-z0-9][A-Za-z0-9._+-]*$/,
  /^apt install (?:gchempaint \(GNOME Chemistry Utils\)|cod-tools \(or query https:\/\/www\.crystallography\.net\/cod\/\))$/,
  // Lean / Netlib / Julia / NuGet / OCaml / Macaulay2
  /^require "[A-Za-z0-9._-]+" \/ "[A-Za-z0-9._ -]+"$/,
  /^curl -O https:\/\/www\.netlib\.org\/[A-Za-z0-9._/-]+$/,
  /^Pkg\.add\("[A-Za-z][A-Za-z0-9_.-]*"\)$/,
  /^\] add [A-Za-z][A-Za-z0-9_.-]*$/,
  /^Install-Package [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^dotnet add package [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^opam install [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^needsPackage "[A-Za-z0-9._-]+"$/,
  // Go / Haskell / Nextflow / Galaxy shed-tools / Octave / Stata / Ruby / Gradle / Darcs
  /^go get [A-Za-z0-9][A-Za-z0-9.-]*(?:\/[A-Za-z0-9._~@-]+)+$/,
  /^cabal install [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^nextflow run [A-Za-z0-9][A-Za-z0-9._-]*\/[A-Za-z0-9._-]+(?: -profile [A-Za-z0-9][A-Za-z0-9._,-]*)?(?: -r [A-Za-z0-9][A-Za-z0-9._-]*)?$/,
  /^shed-tools install --name [A-Za-z0-9][A-Za-z0-9._-]* --owner [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^pkg install(?: -forge)? [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^ssc install [A-Za-z0-9][A-Za-z0-9._-]*$/,
  /^gem install [A-Za-z0-9][A-Za-z0-9._-]*(?: -s https:\/\/(?:rubygems\.org|gem\.coop))?$/,
  /^implementation '[A-Za-z0-9._-]+:[A-Za-z0-9._-]+:[A-Za-z0-9._+-]+'$/,
  /^implementation "[A-Za-z0-9._-]+:[A-Za-z0-9._-]+:[A-Za-z0-9._+-]+"$/,
  /^darcs get https?:\/\/[A-Za-z0-9][A-Za-z0-9.-]*\/[A-Za-z0-9._/-]+$/,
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
 * Validate and sanitize an install command string against hidden clipboard shell/argument injection.
 * Rejects ASCII control characters (including CR/LF), disallowed shell metacharacters,
 * and strings that do not match a strict full-string ecosystem template.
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
  for (const pat of INSTALL_CMD_PATTERNS) {
    if (pat.test(s)) return s;
  }
  return '';
}
