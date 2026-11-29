type VoiceCommand = 'approve' | 'correct' | 'repeat' | 'skip' | 'finish' | 'cancel' | 'explain simply' | 'next step' | 'change language'

const commands: Record<VoiceCommand, string[]> = {
  approve: ['approve', 'मंजूर करें', 'ஒப்புதல்'],
  correct: ['correct', 'सुधारें', 'திருத்து'],
  repeat: ['repeat', 'दोहराएँ', 'மீண்டும்'],
  skip: ['skip', 'छोड़ें', 'தவிர்'],
  finish: ['finish', 'समाप्त करें', 'முடிக்கவும்'],
  cancel: ['cancel', 'रद्द करें', 'ரத்துசெய்'],
  'explain simply': ['explain simply', 'सरल शब्दों में समझाएँ', 'எளிமையாக விளக்குங்கள்'],
  'next step': ['next step', 'अगला कदम', 'அடுத்த படி'],
  'change language': ['change language', 'भाषा बदलें', 'மொழியை மாற்று'],
}

export function parseVoiceCommand(text: string): VoiceCommand | null {
  const phrase = text.trim().toLocaleLowerCase()
  return (Object.keys(commands) as VoiceCommand[]).find(command => commands[command].includes(phrase)) ?? null
}

type VoiceState = 'idle' | 'listening' | 'processing' | 'speaking' | 'error'

type Recognition = {
  lang: string
  continuous: boolean
  interimResults: boolean
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string; confidence?: number }>> }) => void) | null
  onerror: ((event: { error: string }) => void) | null
  onend: (() => void) | null
  onspeechstart: (() => void) | null
  onspeechend: (() => void) | null
  start: () => void
  stop: () => void
  abort: () => void
}

type VoiceOptions = {
  onState: (state: VoiceState) => void
  onTranscript: (text: string) => void
  onError: (message: string) => void
}

export function createVoice({ onState, onTranscript, onError }: VoiceOptions) {
  const browser = window as typeof window & {
    SpeechRecognition?: new () => Recognition
    webkitSpeechRecognition?: new () => Recognition
  }
  const Recognition = browser.SpeechRecognition || browser.webkitSpeechRecognition
  let recognition: Recognition | null = null
  let timer: ReturnType<typeof setTimeout> | undefined
  let silenceTimer: ReturnType<typeof setTimeout> | undefined
  let generation = 0
  let disposed = false
  let manualStop: (() => void) | undefined
  const state = (value: VoiceState) => { if (!disposed) onState(value) }
  const error = (message: string) => { if (!disposed) onError(message) }
  const fail = (message: string) => { state('error'); error(message) }
  const clear = () => {
    if (timer) clearTimeout(timer)
    if (silenceTimer) clearTimeout(silenceTimer)
    timer = undefined
    silenceTimer = undefined
  }

  function cancel() {
    generation++
    clear()
    manualStop = undefined
    if (recognition) {
      const current = recognition
      recognition = null
      current.onresult = null
      current.onerror = null
      current.onend = null
      current.onspeechstart = null
      current.onspeechend = null
      try { current.abort() } catch { /* Already stopped. */ }
    }
    if ('speechSynthesis' in browser) browser.speechSynthesis.cancel()
    state('idle')
  }

  function start(locale: string) {
    cancel()
    if (!Recognition) { fail('Speech recognition is not supported in this browser.'); return }
    let current: Recognition
    try { current = new Recognition() } catch { fail('Could not start speech recognition.'); return }
    recognition = current
    let heard = false
    let failed = false
    let stopped = false
    manualStop = () => { stopped = true }
    current.lang = locale
    current.continuous = false
    current.interimResults = false
    current.onspeechstart = () => {
      if (recognition !== current) return
      if (silenceTimer) clearTimeout(silenceTimer)
      silenceTimer = undefined
      state('listening')
    }
    current.onspeechend = () => { if (recognition === current) state('processing') }
    current.onresult = event => {
      if (recognition !== current) return
      const results = Array.from(event.results, result => result[0]).filter(Boolean)
      const text = results.map(result => result.transcript || '').join(' ').trim()
      if (text && !disposed) {
        heard = true
        onTranscript(text)
        if (results.some(result => typeof result.confidence === 'number' && result.confidence > 0 && result.confidence < 0.6)) {
          error('Speech recognition was uncertain. Please review the text.')
        }
      }
    }
    current.onerror = event => {
      if (recognition !== current) return
      failed = true
      clear()
      fail(event.error === 'no-speech' ? 'No speech was detected. Please try again.' : event.error === 'not-allowed' || event.error === 'service-not-allowed'
        ? 'Microphone permission was denied or speech recognition is unavailable.'
        : `Speech recognition failed: ${event.error}.`)
    }
    current.onend = () => {
      if (recognition !== current) return
      recognition = null
      clear()
      if (failed) return
      if (!heard && !stopped) fail('No speech was detected. Please try again.')
      else state('idle')
    }
    try {
      current.start()
      state('listening')
      silenceTimer = setTimeout(() => {
        if (recognition === current) error('No speech detected yet. Speak now or stop listening.')
      }, 8000)
      timer = setTimeout(() => {
        if (recognition === current) {
          try { current.stop() } catch { cancel(); fail('Could not stop speech recognition.') }
        }
      }, 30000)
    } catch {
      recognition = null
      fail('Could not start speech recognition.')
    }
  }

  function stop() {
    manualStop?.()
    clear()
    if (recognition) {
      state('processing')
      try { recognition.stop() } catch { cancel(); fail('Could not stop speech recognition.') }
    }
  }

  function speak(text: string, locale: string) {
    if (!('speechSynthesis' in browser) || typeof SpeechSynthesisUtterance === 'undefined') {
      cancel()
      fail('Speech playback is not supported in this browser.')
      return
    }
    if (!text.trim()) return
    const current = recognition
    if (!current) cancel()
    else {
      generation++
      clear()
      recognition = null
      current.onresult = null
      current.onerror = null
      browser.speechSynthesis.cancel()
    }
    const id = generation
    const play = () => {
      if (id !== generation || disposed) return
      clear()
      const utterance = new SpeechSynthesisUtterance(text)
      utterance.lang = locale
      utterance.onend = () => { if (id === generation) state('idle') }
      utterance.onerror = () => { if (id === generation) fail('Speech playback failed.') }
      state('speaking')
      browser.speechSynthesis.speak(utterance)
    }
    if (current) {
      current.onend = play
      state('processing')
      timer = setTimeout(() => { if (id === generation) { generation++; fail('Could not stop the microphone for playback.') } }, 3000)
      try { current.abort() } catch { clear(); generation++; fail('Could not stop the microphone for playback.') }
    } else play()
  }

  return {
    supported: Boolean(Recognition), start, stop, speak, cancel,
    dispose() { cancel(); disposed = true },
  }
}
