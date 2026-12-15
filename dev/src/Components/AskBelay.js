import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { CitedText, SourceList, aiErrorMessage } from './AISummary';
import '../assets/App.css';

// Side panel: ask a question, get an answer grounded in the chat history,
// with numbered citations that jump to the source messages.
const AskBelay = ({ question: initialQuestion, askId, channelId, onOpenSource, onCloseClick }) => {
    const [question, setQuestion] = useState(initialQuestion || '');
    const [thisChannelOnly, setThisChannelOnly] = useState(false);
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);
    const [error, setError] = useState('');

    const ask = useCallback((text) => {
        if (!text.trim()) return;
        setLoading(true);
        setError('');
        setResult(null);
        const body = { question: text.trim() };
        if (thisChannelOnly && channelId !== null) body.channel_id = Number(channelId);
        axios.post('/api/ai/ask', body)
        .then(response => setResult(response.data))
        .catch(err => setError(aiErrorMessage(err)))
        .finally(() => setLoading(false));
    }, [thisChannelOnly, channelId]);

    // a question typed in the header search box arrives as a new askId
    useEffect(() => {
        if (initialQuestion) {
            setQuestion(initialQuestion);
            ask(initialQuestion);
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [askId]);

    const handleSubmit = (e) => {
        e.preventDefault();
        ask(question);
    };

    return (
    <div className="container">
        <div className="card ai-panel">
            <div className="card-header d-flex justify-content-between align-items-center">
                <span>✨ Ask Belay</span>
                <button type="button" className="btn-close" aria-label="Close" onClick={onCloseClick} />
            </div>
            <div className="card-body">
                <form onSubmit={handleSubmit}>
                    <textarea className="form-control mb-2" rows="2" value={question}
                        placeholder="e.g. Who is handling the database migration?"
                        onChange={(e) => setQuestion(e.target.value)}
                        onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) handleSubmit(e); }} />
                    <div className="d-flex justify-content-between align-items-center">
                        <div className="form-check mb-0">
                            <input className="form-check-input" type="checkbox" id="ask-scope"
                                disabled={channelId === null}
                                checked={thisChannelOnly && channelId !== null}
                                onChange={(e) => setThisChannelOnly(e.target.checked)} />
                            <label className="form-check-label small" htmlFor="ask-scope">This channel only</label>
                        </div>
                        <button className="btn btn-outline-primary border border-2 border-black text-dark reply-btn" type="submit" disabled={loading}>
                            {loading ? 'Thinking…' : 'Ask'}
                        </button>
                    </div>
                </form>

                {error && <div className="alert alert-warning mt-3 mb-0">{error}</div>}

                {result && (
                    <div className="mt-3">
                        <p className="ai-answer">
                            <CitedText text={result.answer} sources={result.sources} onOpenSource={onOpenSource} />
                        </p>
                        {result.cited.length > 0 && (
                            <>
                                <h6 className="text-muted small mt-3">Sources</h6>
                                <SourceList sources={result.sources} highlight={result.cited} onOpenSource={onOpenSource} />
                            </>
                        )}
                        <p className="text-muted small mt-3 mb-0">
                            Searched {result.sources.length} messages ({result.retrieval} search). Answers can be wrong; check the sources.
                        </p>
                    </div>
                )}
            </div>
        </div>
    </div>
    );
};

export default AskBelay;
