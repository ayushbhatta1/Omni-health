import { Link } from 'react-router-dom';
import { usePageHeading } from '../hooks/usePageHeading';

const modes = [
  ['image', 'Image', 'Check a photo’s format or run image feature extraction.'],
  ['audio', 'Audio', 'Inspect the audio format or process a short recording.'],
  ['video', 'Video', 'Check a container signature or analyze a bounded clip.'],
  ['text', 'Text', 'Inspect a fictional note or try the experimental text model.'],
];

export function Home() {
  const heading = usePageHeading('Home');
  return (
    <div className="container page">
      <div className="intro research-banner">
        <h1 tabIndex={-1} ref={heading}>Multimodal analysis lab</h1>
        <p className="lead">
          Inspect synthetic samples or run experimental models in a private workspace. Clinical accuracy has not been established.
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
