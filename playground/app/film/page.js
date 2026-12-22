export const metadata = { title: 'Spare Key · Slop Sans' };

export default function Film() {
  return (
    <main className="film">
      <header>
        <h1>Spare Key</h1>
        <a href="/">Try Slop Sans →</a>
      </header>
      <video aria-label="Spare Key" controls playsInline poster="/poster.jpg" src="/Spare-Key.mp4">
        <track kind="captions" srcLang="en" label="English" src="/Spare-Key.vtt" />
      </video>
      <small>
        Fictional example with synthetic narration. Passage scores distilled from{' '}
        <a href="https://huggingface.co/ecogpt/dualdet-v3-9b">DualDet-v3-9B</a> by{' '}
        <a href="https://ecogpt.com">EcoGPT</a>.
      </small>
    </main>
  );
}
