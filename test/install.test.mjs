import assert from 'node:assert/strict'
import {spawnSync} from 'node:child_process'
import {existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, symlinkSync, writeFileSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {test} from 'node:test'

function fixture(context) {
  const home = mkdtempSync(join(tmpdir(), 'reel test '))
  context.after(() => rmSync(home, {recursive:true, force:true}))
  const env = {...process.env, HOME:home, CODEX_HOME:join(home, 'codex'), CLAUDE_CONFIG_DIR:join(home, 'claude'), DSH_HOME:join(home,'.dsh')}
  const target = join(home, '.agents', 'skills', 'deepquest-reel')
  const run = (...args) => spawnSync(process.execPath, ['bin/install.mjs', ...args], {env, encoding:'utf8'})
  return {home, target, run, env}
}

test('preview, install, rerun, status and recoverable uninstall', context => {
  const {home, target, run} = fixture(context)
  assert.equal(run('install','--dry-run').status, 0)
  assert.equal(existsSync(target), false)
  assert.equal(run('install').status, 0)
  assert.ok(statSync(join(target,'reel')).mode & 0o100)
  assert.match(run().stdout, /Already installed/)
  assert.match(run('status').stdout, /installed/)
  assert.equal(run('uninstall').status, 0)
  assert.equal(existsSync(target), false)
  assert.ok(readdirSync(join(home,'.agents')).some(name=>name.startsWith('deepquest-reel-backup-')))
})

test('Claude installation stays separate; reject unrecognized flags', context => {
  const {target, run, env} = fixture(context)
  assert.equal(run('--agent','claude').status, 0)
  assert.ok(existsSync(join(env.CLAUDE_CONFIG_DIR,'skills','deepquest-reel','SKILL.md')))
  assert.equal(existsSync(target), false)
  assert.notEqual(run('install','--agent','other').status, 0)
  assert.notEqual(run('--force').status, 0)
})

test('never overwrite modified files or remove a user project', context => {
  const {target, run} = fixture(context)
  assert.equal(run().status, 0)
  const file = join(target, 'SKILL.md')
  writeFileSync(file,'custom')
  assert.notEqual(run().status, 0)
  assert.equal(readFileSync(file,'utf8'),'custom')
  writeFileSync(file,readFileSync('SKILL.md'))
  writeFileSync(join(target,'project.json'),'{}')
  assert.notEqual(run('uninstall').status, 0)
  assert.ok(existsSync(join(target,'project.json')))
})

test('refuse symlinks at destination and in the scripts tree', context => {
  const {home, target, run} = fixture(context)
  mkdirSync(join(home,'.agents','skills'),{recursive:true})
  symlinkSync(home,target)
  assert.notEqual(run().status, 0)
  rmSync(target)
  mkdirSync(target)
  symlinkSync(home,join(target,'scripts'))
  assert.notEqual(run('uninstall').status, 0)
})

test('install to existing roots only and check each host layout', context => {
  const {home,run,target} = fixture(context)
  const hosts = ['DoubaoWork','.workbuddy','.dsh','codex','claude','.trae','.trae-cn','.codebuddy','.workbuddy-ai','.openclaw','Doubao']
  for (const host of hosts) mkdirSync(join(home,host,'skills'),{recursive:true})
  assert.equal(run('install','--agent','detected','--dry-run').status,0)
  assert.equal(existsSync(join(home,'DoubaoWork','skills','deepquest-reel')),false)
  assert.equal(run('install','--agent','detected').status,0)
  for (const host of hosts) assert.ok(existsSync(join(home,host,'skills','deepquest-reel','SKILL.md')))
  assert.equal(existsSync(target),false)
  for (const name of ['doubao','workbuddy','deepseek-harness','codex','claude-code']) assert.match(run('status','--agent',name).stdout,/installed/)
  assert.equal(run('install','--agent','cursor').status,0)
  assert.ok(existsSync(join(target,'SKILL.md')))
  assert.equal(run('install','--dir',join(home,'another agent')).status,0)
  assert.ok(existsSync(join(home,'another agent','deepquest-reel','reel')))
})

test('chat-only prompt does not install anything', context => {
  const {home,run} = fixture(context)
  assert.match(run('prompt').stdout,/分镜/)
  assert.deepEqual(readdirSync(home),[])
})

test('explicit custom roots and WorkBuddy aliases cannot write through a linked skills directory', context => {
  const {home, run} = fixture(context)
  const folder = join(home, '.workbuddy')
  mkdirSync(folder)
  symlinkSync(home, join(folder, 'skills'))
  assert.notEqual(run('install', '--agent', 'workboddy').status, 0)
  assert.notEqual(run('install', '--dir', join(folder, 'skills')).status, 0)
  assert.equal(existsSync(join(home, 'deepquest-reel')), false)
})
