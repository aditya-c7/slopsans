'use client';

import { useEffect, useRef, useState } from 'react';

const example = 'Let that sink in.\n\nLet that sink into the sand.';

export default function Playground() {
  const editor = useRef(null);
  const [empty, setEmpty] = useState(true);
  const [show, setShow] = useState(true);

  useEffect(() => {
    if (window.matchMedia('(pointer: fine)').matches) editor.current.focus();
  }, []);

  function replace(text) {
    const field = editor.current;
    field.value = text;
    field.focus();
    field.setSelectionRange(0, 0);
    field.scrollTop = 0;
    setEmpty(!text);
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
        onChange={(event) => setEmpty(!event.target.value)}
      />
      <footer>
        <button onClick={() => replace(empty ? example : '')}>
          {empty ? 'Try example' : 'Clear'}
        </button>
        <button role="switch" aria-checked={show} onClick={() => setShow(!show)}>
          Underlines <span aria-hidden="true" />
        </button>
      </footer>
      <small>
        Offline scorer built with{' '}
        <a href="https://huggingface.co/ecogpt/dualdet-v3-9b">DualDet-v3-9B</a> by{' '}
        <a href="https://ecogpt.com">EcoGPT</a> · <a href="/film/">Watch the film</a>
      </small>
    </main>
  );
}
