import { useEffect, useRef } from 'react';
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
  const heading = useRef<HTMLHeadingElement>(null);
  // Move focus to the result so keyboard and screen reader users land on it
  useEffect(() => { heading.current?.focus(); }, [result]);
  if (result.urgent) {
    return (
      <section className="result" aria-labelledby="result-heading">
        <div className="urgent" role="alert">
          <h2 id="result-heading" className="urgent__title" tabIndex={-1} ref={heading}>Get urgent help now</h2>
          <p>{result.urgent_message}</p>
          <ul className="urgent__actions">
            <li><a href="tel:911">Call 911</a></li>
            <li><a href="tel:988">Call 988 (US crisis line)</a></li>
            <li><a href="sms:988">Text 988</a></li>
          </ul>
        </div>
        <ClinicalNotice text={result.disclaimer} />
      </section>
    );
  }
  return (
    <section className="result card" aria-labelledby="result-heading">
      <h2 id="result-heading" tabIndex={-1} ref={heading}>{result.mode === 'inspection' ? 'Input inspection' : 'Processing summary'}</h2>
      {result.uncertainty && <p className="muted">{result.uncertainty}</p>}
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
