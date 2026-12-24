import { useEffect, useRef, useState } from 'react';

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
      const sample = text
        .replace(/[\u00AD\u200B\u200C\u200D\u2060\uFEFF]/g, '')
        .replace(/[\u00A0\u1680\u2000-\u200A\u202F\u205F\u3000]/g, ' ')
        .replace(/[\u2010\u2011]/g, '-')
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
        {signal && words > 160 ? ' · first 160 words' : ''}
      </output>
    </>
  );
}
