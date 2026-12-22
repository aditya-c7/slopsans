// MiniLM uses uncased BERT WordPiece. Input is already limited to 160 words by the editor.
const vocab = new Map(vocabulary.map((word,i)=>[word,i]))
function tokenize(text) {
  const pieces = text.toLowerCase().normalize('NFD').replace(/\p{Mn}/gu,'')
    .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\ufffd]/g,'')
    .match(/[!-/:-@\[-`{-~\p{P}\p{Script=Han}]|[^\s!-/:-@\[-`{-~\p{P}\p{Script=Han}]+/gu) || []
  const ids = [101]
  for (const word of pieces) {
    const start = ids.length
    let i=0
    while (i<word.length) {
      let j = word.length
      if (j>100) j=0
      while (j>i && !vocab.has((i?'##':'') + word.slice(i,j))) j--
      if (j<=i) {
        ids.length=start
        ids.push(100)
        break
      }
      ids.push(vocab.get((i?'##':'') + word.slice(i,j)))
      i=j
    }
    if (ids.length>=319) break
  }
  ids.length=Math.min(ids.length,319)
  ids.push(102)
  return ids
}
const bytes = str=>Uint8Array.fromBase64 ? Uint8Array.fromBase64(str) : Uint8Array.from(atob(str),c=>c.charCodeAt(0))
ort.env.wasm.numThreads = 1
ort.env.wasm.simd = true
const runtime = URL.createObjectURL(new Blob([bytes(wasm)],{type:'application/wasm'}))
ort.env.wasm.wasmPaths = {'ort-wasm-simd.wasm':runtime}
const session = ort.InferenceSession.create(bytes(network),{executionProviders:['wasm'],graphOptimizationLevel:'basic'}).finally(()=>URL.revokeObjectURL(runtime))
window.neuralScore = async text=>{
  const model = await session
  const tokens = tokenize(text)
  const ids=new ort.Tensor('int64',BigInt64Array.from(tokens,BigInt),[tokens.length])
  return (await model.run({ids}))[model.outputNames[0]].data[0]
}
