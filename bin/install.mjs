#!/usr/bin/env node
import {createHash} from 'node:crypto'
import {existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync} from 'node:fs'
import {homedir} from 'node:os'
import {dirname, join, resolve} from 'node:path'
import {fileURLToPath} from 'node:url'
import {parseArgs} from 'node:util'

const root = fileURLToPath(new URL('../', import.meta.url))
const pkg = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8'))
const manifest = 'SOURCE-MANIFEST.sha256'
const digest = bytes => createHash('sha256').update(bytes).digest('hex')
const targets = new Map([
  ['shared', '.agents'], ['codex', process.env.CODEX_HOME || '.codex'],
  ['claude', process.env.CLAUDE_CONFIG_DIR || '.claude'], ['workbuddy', '.workbuddy'],
  ['workbuddy-ai', '.workbuddy-ai'], ['doubao', 'DoubaoWork'], ['doubao-legacy', 'Doubao'],
  ['deepseek', process.env.DSH_HOME || '.dsh'], ['openclaw', '.openclaw'],
  ['codebuddy', '.codebuddy'], ['trae', '.trae'], ['trae-cn', '.trae-cn']
])
const aliases = new Map([
  ['claude-code','claude'], ['deepseek-harness','deepseek'], ['doubaowork','doubao'], ['workboddy','workbuddy'],
  ...['cursor','gemini-cli','opencode','github-copilot','qwen-code','kimi-cli','windsurf'].map(name=>[name,'shared'])
])
const help = `Deepquest Reel ${pkg.version}
  deepquest-reel install [--agent NAME | --dir SKILLS_DIR] [--dry-run]
  deepquest-reel status [--agent NAME | --dir SKILLS_DIR]
  deepquest-reel uninstall [--agent NAME | --dir SKILLS_DIR] [--dry-run]
  deepquest-reel list | prompt

Default: shared (~/.agents/skills). Use --agent detected for existing skills directories.
Targets: ${[...targets.keys()].join(', ')}.
Aliases: ${[...aliases.keys()].join(', ')}.

Only installs the Skill. No credentials, postinstall hooks, Python downloads or model requests.
Uninstall moves an unchanged installation into a backup outside the skills directory.`

function bundle() {
  const data = readFileSync(join(root, manifest))
  const files = new Map([[manifest, data]])
  const allowed = new Set([...pkg.files, 'README.md', 'LICENSE'])
  allowed.delete('bin/install.mjs')
  allowed.delete(manifest)
  for (const entry of data.toString().trimEnd().split('\n')) {
    const [hash, name] = entry.split('  ')
    if (!allowed.delete(name) || !/^(scripts\/)?[\w.-]+$/.test(name) || name.includes('..')) throw Error('Unexpected manifest entry')
    const path = join(root, name)
    if (!lstatSync(path).isFile()) throw Error(`Not a regular file: ${name}`)
    const bytes = readFileSync(path)
    if (digest(bytes) !== hash) throw Error(`Checksum mismatch: ${name}`)
    files.set(name, bytes)
  }
  if (allowed.size) throw Error(`Incomplete manifest: ${[...allowed].join(', ')}`)
  return files
}

function inspect(target, files) {
  const info = lstatSync(target, {throwIfNoEntry: false})
  if (!info) return 'absent'
  if (!info.isDirectory()) throw Error('Refusing a symlink or non-directory destination')
  const pending = new Set(files.keys())
  for (const dir of ['', 'scripts']) {
    for (const name of readdirSync(join(target, dir))) {
      const relative = dir ? `${dir}/${name}` : name
      const path = join(target, relative)
      const stat = lstatSync(path)
      if (relative === 'scripts' && stat.isDirectory()) continue
      if (!pending.delete(relative) || !stat.isFile() || !readFileSync(path).equals(files.get(relative))) return 'different'
    }
    if (!dir && !existsSync(join(target, 'scripts'))) return 'different'
  }
  return pending.size ? 'different' : 'installed'
}

function apply(action, agent, parent, dryRun, files) {
  if (lstatSync(parent, {throwIfNoEntry:false})?.isSymbolicLink()) throw Error('Use --dir with the real skills directory, not a symlink')
  const target = join(parent, pkg.name)
  const state = inspect(target, files)
  console.log(`Deepquest Reel ${pkg.version} · ${agent}\n${target} · ${state}`)
  if (action === 'status') return
  if (state === 'different') throw Error('Local changes, another version or extra files detected. Move the directory aside first. Nothing changed.')
  if (action === 'uninstall' && state === 'absent') return
  if (action === 'install' && state === 'installed') return console.log('Already installed. Nothing changed.')
  if (dryRun) return console.log(`Dry run: would ${action}. Nothing changed.`)
  if (action === 'uninstall') {
    const backup = mkdtempSync(join(dirname(parent), 'deepquest-reel-backup-'))
    renameSync(target, join(backup, pkg.name))
    return console.log(`Removed from skills. Backup: ${backup}`)
  }
  mkdirSync(parent, {recursive: true, mode: 0o700})
  const temp = mkdtempSync(join(parent, '.deepquest-reel-'))
  try {
    for (const [name, bytes] of files) {
      const path = join(temp, name)
      mkdirSync(dirname(path), {recursive: true, mode: 0o700})
      writeFileSync(path, bytes, {flag: 'wx', mode: name === 'reel' ? 0o755 : 0o644})
    }
    if (inspect(temp, files) !== 'installed' || inspect(target, files) !== 'absent') throw Error('Destination changed or verification failed')
    renameSync(temp, target)
  } finally {
    rmSync(temp, {recursive: true, force: true})
  }
  console.log(`Installed ${files.size} verified files. Start a new session and ask for deepquest-reel.\nLocal video tools need Python 3.11+, FFmpeg and dependencies. See README.md.`)
}

function main() {
  const {values, positionals} = parseArgs({allowPositionals:true, options:{
    agent:{type:'string'}, dir:{type:'string'}, 'dry-run':{type:'boolean'},
    help:{type:'boolean',short:'h'}, version:{type:'boolean',short:'v'}
  }})
  if (values.help) return console.log(help)
  if (values.version) return console.log(pkg.version)
  const action = positionals[0] || 'install'
  if (positionals.length > 1 || !['install','uninstall','status','list','prompt'].includes(action)) throw Error(help)
  const files = bundle()
  if (action === 'prompt') return console.log(files.get('PROMPT.md').toString().trim())
  if (values.dir !== undefined && (values.agent || !values.dir.trim())) throw Error(help)
  const roots = new Map([...targets].map(([name,base])=>[name,resolve(homedir(),base,'skills')]))
  if (action === 'list') {
    for (const [name,parent] of roots) console.log(`${existsSync(parent)?'found':'—'}\t${name}\t${parent}`)
    return
  }
  const selected = values.agent?.toLowerCase() ?? 'shared'
  const agent = aliases.get(selected) || selected
  if (agent === 'detected') {
    const found = [...roots].filter(([,parent])=>lstatSync(parent,{throwIfNoEntry:false})?.isDirectory())
    if (!found.length) throw Error('No existing skills directory. Choose --agent or --dir.')
    for (const [name,parent] of found) {
      try { apply(action,name,parent,values['dry-run'],files) }
      catch (error) { console.error(`${name}: ${error.message}`); process.exitCode = 1 }
    }
    return
  }
  if (!roots.has(agent)) throw Error(help)
  apply(action,values.dir?'custom':agent,values.dir?resolve(values.dir):roots.get(agent),values['dry-run'],files)
}

try {
  main()
} catch (error) {
  console.error(error.message)
  process.exitCode = 1
}
