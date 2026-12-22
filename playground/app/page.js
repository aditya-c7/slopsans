'use client';

import { useEffect, useRef, useState } from 'react';

const example = 'Let that sink in.\n\nLet that sink into the sand.';

export default function Playground() {
  const editor = useRef(null);
  const meter = useRef(null);
  const [text, setText] = useState('');
  const [show, setShow] = useState(true);
  const [signal, setSignal] = useState('');
  const words = text.match(/\S+/g)?.length ?? 0;
  const empty = !text;

  useEffect(() => {
    if (words < 45) return;
    const timer = setTimeout(async () => {
      await document.fonts.ready;
      if (editor.current?.value !== text || !document.fonts.check('17px Slop')) return;
      const sample = text
        .trim()
        .split(/\s+/, 160)
        .join(' ')
        .replaceAll('’', "'")
        .replaceAll('\\n', ' ')
        .replace(/[0-9]+/g, '0')
        .replace(/[^a-zA-Z0 ,.'?!:;-]+/g, ' ')
        .replace(/ +/g, ' ')
        .trim();
      if (sample.length > 8000 || sample.split(' ').length < 40) return;
      const field = meter.current;
      field.textContent = ' ' + sample + ' ';
      field.style.fontFeatureSettings = '"calt" 0, "ss03" 0';
      const base = field.getBoundingClientRect().width;
      field.style.fontFeatureSettings = '"calt" 0, "ss03" 1';
      const delta = field.getBoundingClientRect().width - base;
      field.textContent = '';
      if (delta !== 0) {
        setSignal(
          delta >= Number(process.env.NEXT_PUBLIC_SLOP_CUTOFF)
            ? 'Strong AI-style signal'
            : 'No strong AI-style signal',
        );
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [text, words]);

  function edit(value) {
    setSignal('');
    setText(value);
  }

  useEffect(() => {
    if (window.matchMedia('(pointer: fine)').matches) editor.current.focus();
  }, []);

  function replace(text) {
    const field = editor.current;
    field.value = text;
    field.focus();
    field.setSelectionRange(0, 0);
    field.scrollTop = 0;
    edit(text);
  }

  return (
    <main>
      <header>
        <h1>
          <span>Slop</span> Sans
        </h1>
        <a href="/SlopSans.ttf" download>
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <path
              d="M8 1v10m-4-4 4 4 4-4M2 11v3h12v-3"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          Download font
        </a>
      </header>
      <textarea
        ref={editor}
        aria-label="Try Slop Sans"
        placeholder="Paste or type here…"
        spellCheck={false}
        autoCorrect="off"
        autoCapitalize="off"
        autoComplete="off"
        className={show ? '' : 'plain'}
        onChange={(event) => edit(event.target.value)}
      />
      <span ref={meter} className="meter" aria-hidden="true" />
      <output title="Style cues can’t establish authorship.">
        {signal}
        {signal && words > 160 ? ' · first 160 words' : ''}
      </output>
      <footer>
        <button onClick={() => replace(empty ? example : '')}>
          {empty ? 'Try example' : 'Clear'}
        </button>
        <span className="count">
          {words.toLocaleString('en-US')} {words === 1 ? 'word' : 'words'}
        </span>
        <button role="switch" aria-checked={show} onClick={() => setShow(!show)}>
          Underlines <span aria-hidden="true" />
        </button>
      </footer>
      <small>
        Trained with <a href="https://huggingface.co/ecogpt/dualdet-v3-9b">DualDet-v3-9B</a> by{' '}
        <a href="https://ecogpt.com">EcoGPT</a> · <a href="/film/">Film</a>
      </small>
    </main>
  );
}
