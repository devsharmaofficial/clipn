import React, { useState, useEffect } from 'react';
import { Key, Eye, EyeOff, Check } from 'lucide-react';
import { getApiUrl } from '../config';

export default function KeyInput({ onKeySet, savedKey }) {
    const [key, setKey] = useState(savedKey || '');
    const [isVisible, setIsVisible] = useState(false);
    const [isSaved, setIsSaved] = useState(!!savedKey);
    const [modelKeySaved, setModelKeySaved] = useState(false);

    useEffect(() => {
        let active = true;
        fetch(getApiUrl('/api/product/model'))
            .then((response) => response.ok ? response.json() : null)
            .then((model) => {
                if (active && model?.mode === 'gemini' && model?.has_api_key) setModelKeySaved(true);
            })
            .catch(() => {});
        return () => { active = false; };
    }, []);

    useEffect(() => {
        if (savedKey) setKey(savedKey);
    }, [savedKey]);

    const handleSave = () => {
        if (key.trim().length > 0) {
            onKeySet(key);
            setIsSaved(true);
        }
    };

    if (modelKeySaved && !savedKey) return (
        <div className="card p-4 sm:p-6 mb-8 animate-fade">
            <div className="flex items-center gap-3">
                <div className="p-2 bg-paper3 rounded-input text-ok"><Check size={18} /></div>
                <div><h2 className="font-display lowercase text-lg text-ink">Gemini key already configured</h2>
                    <p className="text-xs text-muted mt-1">Clipn will reuse the saved Model Settings key. You do not need to enter it again.</p></div>
            </div>
        </div>
    );

    return (
        <div className="card p-4 sm:p-6 mb-8 animate-fade">
            <div className="flex items-center gap-3 mb-4">
                <div className="p-2 bg-paper3 rounded-input text-brass">
                    <Key size={18} />
                </div>
                <h2 className="font-display lowercase text-lg text-ink">Optional Gemini key</h2>
            </div>

            <div className="flex flex-col sm:flex-row gap-3">
                <div className="relative sm:flex-1">
                    <input
                        type={isVisible ? "text" : "password"}
                        value={key}
                        onChange={(e) => {
                            setKey(e.target.value);
                            setIsSaved(false);
                        }}
                        placeholder="AIzaSy..."
                        className="input-field pr-12 font-mono"
                    />
                    <button
                        onClick={() => setIsVisible(!isVisible)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-ink transition-colors"
                    >
                        {isVisible ? <EyeOff size={18} /> : <Eye size={18} />}
                    </button>
                </div>
                <button
                    onClick={handleSave}
                    disabled={!key || isSaved}
                    className={isSaved ? 'badge-ok px-4 cursor-default' : 'btn-primary'}
                >
                    {isSaved ? <><Check size={14} /> Ready</> : 'Set Key'}
                </button>
            </div>
            <p className="mt-3 text-xs text-muted">
                For a saved server-side setup, choose Gemini API in Model Settings and save your key there. This key stays in this browser and is sent with clip jobs and other AI tools that need Gemini.
                <br />
                <a
                    href="https://aistudio.google.com/app/apikey"
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-brass hover:underline mt-1 inline-block"
                >
                    Get your free Gemini API Key here →
                </a>
            </p>
        </div>
    );
}
