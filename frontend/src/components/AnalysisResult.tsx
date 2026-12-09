import type { AnalysisResponse } from '../services/api';

export function ClinicalNotice({ text }: { text: string }) {
  return (
    <div className="notice">
      <p className="notice__title">Not a diagnosis</p>
      <p>{text}</p>
    </div>
  );
}

export function AnalysisResult({ result }: { result: AnalysisResponse }) {
  if (result.urgent) {
    return (
      <section className="result" aria-labelledby="result-heading">
        <div className="urgent" role="alert">
          <h2 id="result-heading" className="urgent__title">Get urgent help now</h2>
          <p>{result.urgent_message}</p>
        </div>
        <ClinicalNotice text={result.disclaimer} />
      </section>
    );
  }
  return (
    <section className="result card" aria-labelledby="result-heading">
      <h2 id="result-heading">Processing summary</h2>
      <ClinicalNotice text={result.disclaimer} />
      <h3>What the pipeline produced</h3>
      <ul className="result__list">
        {result.findings.map((finding, index) => <li key={index}>{finding}</li>)}
      </ul>
      {result.recommendations.length > 0 && (
        <>
          <h3>Next steps</h3>
          <ul className="result__list">
            {result.recommendations.map((item, index) => <li key={index}>{item}</li>)}
          </ul>
        </>
      )}
    </section>
  );
}
