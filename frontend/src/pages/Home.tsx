import { Link } from 'react-router-dom';
import { usePageHeading } from '../hooks/usePageHeading';

const modes = [
  ['image', 'Image', 'Submit a sample photo for image feature extraction.'],
  ['audio', 'Audio', 'Send a short recording through the audio pipeline.'],
  ['video', 'Video', 'Process a sample clip with the video analyzer.'],
  ['text', 'Text', 'Enter a fictional symptom description.'],
];

export function Home() {
  const heading = usePageHeading('Home');
  return (
    <div className="container page">
      <div className="intro">
        <h1 tabIndex={-1} ref={heading}>Multimodal analysis lab</h1>
        <p className="lead">
          Explore four experimental pipelines with synthetic or de-identified inputs. These models have no
          established clinical accuracy, and nothing here is a diagnosis.
        </p>
      </div>
      <ul className="mode-grid">
        {modes.map(([type, title, detail]) => (
          <li key={type} className="card mode-card">
            <h2><Link to={'/analysis?type=' + type} className="mode-card__link">{title}</Link></h2>
            <p>{detail}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
