import React from 'react';
import '../assets/App.css';

// Text with [n] citation markers turned into buttons that open source n.
export const CitedText = ({ text, sources, onOpenSource }) => {
    const parts = text.split(/(\[\d+\])/g);
    return (
        <span className="ai-text">
            {parts.map((part, i) => {
                const match = part.match(/^\[(\d+)\]$/);
                const source = match && sources.find(s => s.n === Number(match[1]));
                if (!source) return <React.Fragment key={i}>{part}</React.Fragment>;
                return (
                    <button key={i} type="button" className="ai-cite"
                        title={`@${source.username} in #${source.channel_name}: ${source.snippet}`}
                        onClick={() => onOpenSource(source)}>
                        {source.n}
                    </button>
                );
            })}
        </span>
    );
};

// Numbered list of the messages an answer or summary was built from.
export const SourceList = ({ sources, highlight, onOpenSource }) => (
    <ol className="ai-sources list-unstyled mb-0">
        {sources.filter(s => !highlight || highlight.includes(s.n)).map(source => (
            <li key={source.n}>
                <button type="button" className="ai-source" onClick={() => onOpenSource(source)}>
                    <span className="ai-cite">{source.n}</span>
                    <span>
                        <strong>@{source.username}</strong>
                        <span className="text-muted"> in #{source.channel_name}{source.is_reply ? ' (thread reply)' : ''}</span>
                        <span className="d-block ai-snippet">{source.snippet}</span>
                    </span>
                </button>
            </li>
        ))}
    </ol>
);

const cite = (numbers) => numbers.map(n => `[${n}]`).join('');

// Card showing a structured summary from /api/ai/.../catchup or /summary.
const AISummary = ({ title, result, onOpenSource, onClose }) => {
    const { summary, sources } = result;
    return (
        <div className="ai-card card my-3">
            <div className="card-header d-flex justify-content-between align-items-center">
                <span>✨ {title}</span>
                <button type="button" className="btn-close" aria-label="Close summary" onClick={onClose} />
            </div>
            <div className="card-body">
                <p className="mb-2">{summary.tldr}</p>
                {summary.key_points.length > 0 && (
                    <ul className="mb-2">
                        {summary.key_points.map((p, i) => (
                            <li key={i}>
                                <CitedText text={`${p.point} ${cite(p.sources)}`} sources={sources} onOpenSource={onOpenSource} />
                            </li>
                        ))}
                    </ul>
                )}
                {summary.action_items.length > 0 && (
                    <>
                        <h6 className="mt-3">Action items</h6>
                        <ul className="mb-2">
                            {summary.action_items.map((a, i) => (
                                <li key={i}>{a.owner && <strong>{a.owner}: </strong>}{a.task}</li>
                            ))}
                        </ul>
                    </>
                )}
                {summary.open_questions.length > 0 && (
                    <>
                        <h6 className="mt-3">Open questions</h6>
                        <ul className="mb-0">
                            {summary.open_questions.map((q, i) => <li key={i}>{q}</li>)}
                        </ul>
                    </>
                )}
            </div>
        </div>
    );
};

export const aiErrorMessage = (error) =>
    error.response?.data?.error || 'The assistant is unavailable right now, please try again.';

export default AISummary;
