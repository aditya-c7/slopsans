import { useEffect, useRef, useState } from 'react';

const WINDOW = 160;
const STRIDE = 80;

function cleanSample(input) {
  return input
    .trim()
    .replaceAll('’', "'")
    .replaceAll('\\n', ' ')
    .replace(/[0-9]+/g, '0')
    .replace(/[^a-zA-Z0 ,.'?!:;-]+/g, ' ')
    .replace(/ +/g, ' ')
    .trim();
}

function windows(text) {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (words.length <= WINDOW) return [words.join(' ')];
  const out = [];
  for (let start = 0; start < words.length; start += STRIDE) {
    const slice = words.slice(start, start + WINDOW);
    if (slice.length < 45) break;
    out.push(slice.join(' '));
    if (start + WINDOW >= words.length) break;
  }
  return out;
}

export default function Signal({ text, words }) {
  const meter = useRef(null);
  const [signal, setSignal] = useState('');
  useEffect(() => {
    setSignal('');
    if (words < 45) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      await document.fonts.ready;
      if (cancelled || !document.fonts.check('17px Slop')) return;
      const field = meter.current;
      let best = null;
      for (const window of windows(text)) {
        const sample = cleanSample(window);
        if (sample.length > 8000 || sample.split(' ').length < 40) continue;
        field.textContent = ' ' + sample + ' ';
        field.style.fontFeatureSettings = '"calt" 0, "ss03" 0';
        const base = field.getBoundingClientRect().width;
        field.style.fontFeatureSettings = '"calt" 0, "ss03" 1';
        const delta = field.getBoundingClientRect().width - base;
        if (best === null || delta > best) best = delta;
      }
      field.textContent = '';
      if (best !== null && best !== 0) {
        setSignal(
          best >= Number(process.env.NEXT_PUBLIC_SLOP_CUTOFF)
            ? 'Strong AI-style signal'
            : 'No strong AI-style signal',
        );
      }
    }, 300);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [text, words]);

  return (
    <>
      <span ref={meter} className="meter" aria-hidden="true" />
      <output title="Style cues can’t establish authorship.">
        {signal}
        {signal && words > WINDOW ? ' · scored in 160-word windows' : ''}
      </output>
    </>
  );
}
