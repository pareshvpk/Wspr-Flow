import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import ts from 'typescript'

const source = await readFile(new URL('./src/voice.ts', import.meta.url), 'utf8')
const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } }).outputText
const { createVoice, parseVoiceCommand } = await import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`)
assert.equal(parseVoiceCommand('  APPROVE  '), 'approve')
assert.equal(parseVoiceCommand('अगला कदम'), 'next step')
assert.equal(parseVoiceCommand('மொழியை மாற்று'), 'change language')
assert.equal(parseVoiceCommand('दोहराएँ'), 'repeat')
assert.equal(parseVoiceCommand('தவிர்'), 'skip')
assert.equal(parseVoiceCommand('???? ???'), null)
assert.equal(parseVoiceCommand('please approve this'), null)
assert.equal(parseVoiceCommand(''), null)
let current
class Recognition {
  constructor() { current = this }
  start() {}
  stop() { this.onend?.() }
  abort() { this.onend?.() }
}
class Utterance { constructor(text) { this.text = text } }
globalThis.SpeechSynthesisUtterance = Utterance
let played = []
globalThis.window = { SpeechRecognition: Recognition, speechSynthesis: { cancel() {}, speak: utterance => played.push(utterance) } }
const states = [], errors = [], transcripts = []
const voice = createVoice({ onState: value => states.push(value), onError: value => errors.push(value), onTranscript: value => transcripts.push(value) })
const timers = new Map()
const realSetTimeout = globalThis.setTimeout, realClearTimeout = globalThis.clearTimeout
let timerId = 0
globalThis.setTimeout = (callback, delay) => { const id = ++timerId; timers.set(id, { callback, delay }); return id }
globalThis.clearTimeout = id => timers.delete(id)
voice.start('hi-IN')
assert.equal(current.lang, 'hi-IN')
const silence = [...timers.values()].find(timer => timer.delay === 8000)
assert.ok(silence)
silence.callback()
assert.match(errors.pop(), /No speech detected yet/)
current.onspeechstart()
current.onspeechend()
assert.equal(states.at(-1), 'processing')
current.onresult({ results: [[{ transcript: 'नमस्ते', confidence: 0.3 }]] })
assert.deepEqual(transcripts, ['नमस्ते'])
assert.match(errors.pop(), /uncertain/)
current.onend()
voice.start('en-IN')
current.onend()
assert.match(errors.pop(), /No speech/)
assert.equal(states.at(-1), 'error')
voice.start('en-IN')
voice.stop()
assert.equal(errors.length, 0)
voice.start('en-IN')
current.onerror({ error: 'not-allowed' })
current.onend()
assert.match(errors.pop(), /permission/)
assert.equal(states.at(-1), 'error')
assert.equal(errors.length, 0)
voice.start('en-IN')
const staleResult = current.onresult
voice.speak('Hello', 'en-IN')
staleResult({ results: [[{ transcript: 'playback' }]] })
assert.deepEqual(transcripts, ['नमस्ते'])
assert.equal(played[0].lang, 'en-IN')
assert.equal(states.at(-1), 'speaking')
played[0].onend()
assert.equal(states.at(-1), 'idle')
voice.dispose()
delete window.SpeechRecognition
const unsupported = createVoice({ onState() {}, onTranscript() {}, onError: value => errors.push(value) })
unsupported.start('en-IN')
assert.match(errors.pop(), /not supported/)
globalThis.setTimeout = realSetTimeout
globalThis.clearTimeout = realClearTimeout
console.log('Voice checks passed')
