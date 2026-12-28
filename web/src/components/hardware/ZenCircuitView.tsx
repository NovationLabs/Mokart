import React, { useEffect, useRef, useState } from 'react';
import './ZenCircuitView.css';

export const hardwareBuild = { version: 'V1', projectId: '3jah6vipwr' } as const;
const zenOrigin = 'https://zencircuitlab.com';

// The official embed renders at a fixed viewport so its responsive toolbar
// cannot jump into the cropped viewing area when the Mokart page resizes.
const FRAME_WIDTH = 1600;
const FRAME_HEIGHT = 1300;
const VIEW_WIDTH = 1160;
const TOP_CROP = 80;
const BOTTOM_CROP = 18;
const MAX_SCALE = 0.44;
const OFFSCREEN_GRACE_MS = 45_000;

export function zenViewScale(width: number): number {
    return Math.min(MAX_SCALE, Math.max(0.01, width / VIEW_WIDTH));
}

export default function ZenCircuitView() {
    const viewport = useRef<HTMLDivElement>(null);
    const [scale, setScale] = useState(MAX_SCALE);
    const [mounted, setMounted] = useState(false);
    const [generation, setGeneration] = useState(0);
    const [loading, setLoading] = useState(true);
    const { version, projectId } = hardwareBuild;

    useEffect(() => {
        const node = viewport.current;
        if (!node) return;
        const measure = () => {
            if (node.clientWidth > 0) setScale(zenViewScale(node.clientWidth));
        };
        measure();
        if (typeof ResizeObserver !== 'undefined') {
            const observer = new ResizeObserver(measure);
            observer.observe(node);
            return () => observer.disconnect();
        }
        window.addEventListener('resize', measure);
        return () => window.removeEventListener('resize', measure);
    }, []);

    useEffect(() => {
        const node = viewport.current;
        if (!node) return;
        // One live Zen instance only. Don't start the simulator offscreen.
        // Release it after the visitor has been away for a while.
        if (typeof IntersectionObserver === 'undefined') {
            setMounted(true);
            return;
        }
        let timeout: ReturnType<typeof setTimeout> | undefined;
        let active = true;
        const cancel = () => {
            if (timeout !== undefined) clearTimeout(timeout);
            timeout = undefined;
        };
        const observer = new IntersectionObserver(([entry]) => {
            if (!active) return;
            cancel();
            if (entry.isIntersecting) {
                setMounted(true);
            } else {
                timeout = setTimeout(() => {
                    if (active) { setMounted(false); setLoading(true); }
                }, OFFSCREEN_GRACE_MS);
            }
        }, { rootMargin: '400px 0px' });
        observer.observe(node);
        return () => { active = false; cancel(); observer.disconnect(); };
    }, []);

    function reset() {
        setLoading(true);
        setGeneration(value => value + 1);
        setMounted(true);
    }

    return (
        <section className="mk-zen" aria-label={`Mokart Build ${version} live circuit simulation`}>
            <div className="mk-zen-header">
                <span className="mk-zen-caption"><span className="mk-zen-dot" aria-hidden="true" />Circuit simulation <span className="mk-zen-revision">{version}</span></span>
                <a href={`${zenOrigin}/p/${projectId}`} target="_blank" rel="noopener noreferrer" aria-label="Open full Zen Circuit Lab simulator in a new tab">Full simulator <span aria-hidden="true">↗</span></a>
            </div>
            <div ref={viewport} className="mk-zen-viewport" style={{ height: (FRAME_HEIGHT - TOP_CROP - BOTTOM_CROP) * scale }}>
                {mounted ? <iframe
                    key={generation}
                    className="mk-zen-frame"
                    src={`${zenOrigin}/embed/${projectId}`}
                    title={`Mokart Build ${version} — live simulation by Zen Circuit Lab`}
                    width={FRAME_WIDTH}
                    height={FRAME_HEIGHT}
                    style={{ transform: `translateX(-50%) scale(${scale})`, top: -TOP_CROP * scale }}
                    tabIndex={-1}
                    referrerPolicy="no-referrer"
                    sandbox="allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox"
                    onLoad={() => setLoading(false)}
                /> : null}
                {(!mounted || loading) && <div className="mk-zen-loading" role="status">Loading circuit…</div>}
            </div>
            <div className="mk-zen-footer">
                <span>Drag to pan · Scroll or pinch to zoom</span>
                <button type="button" className="mk-zen-reset" onClick={reset} title="Reload the published circuit and reset the simulation">Reset circuit</button>
            </div>
            <p className="mk-zen-source">Simulation powered by Zen Circuit Lab · Build {version} by Leo</p>
        </section>
    );
}
