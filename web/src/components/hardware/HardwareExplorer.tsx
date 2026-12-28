import React, { memo, useCallback, useEffect, useId, useRef, useState } from 'react';
import CircuitDiagram from './CircuitDiagram';
import { circuitParts, diagramComponents, circuitWires, diagramViewBox, hardwareBuild } from './circuitData';
import './HardwareExplorer.css';

type Box = [number, number, number, number];
type Point = { x: number; y: number };
const initial = [...diagramViewBox] as Box;
const Diagram = memo(CircuitDiagram);
const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v));
const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y);
const midpoint = (a: Point, b: Point): Point => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });

function bounded(box: Box): Box {
    const [x, y, w, h] = initial;
    return [
        clamp(box[0], x - box[2] * .35, x + w - box[2] * .65),
        clamp(box[1], y - box[3] * .35, y + h - box[3] * .65),
        box[2], box[3],
    ];
}

export default function HardwareExplorer() {
    const { version, projectId } = hardwareBuild;
    const id = useId();
    const svg = useRef<SVGSVGElement>(null);
    const action = useRef<HTMLButtonElement>(null);
    const boxRef = useRef<Box>(initial);
    const frame = useRef<number | null>(null);
    const pointers = useRef(new Map<number, Point>());
    const start = useRef<Point | null>(null);
    const moved = useRef(false);
    const [box, setBox] = useState<Box>(initial);
    const [selected, setSelected] = useState<string | null>(null);
    const [touchExplore, setTouchExplore] = useState(false);
    const [live, setLive] = useState(false);
    const part = circuitParts.find(p => p.id === selected);
    const changed = box.some((v, i) => Math.abs(v - initial[i]) > .001);

    const choose = useCallback((partId: string) => setSelected(partId), []);
    const update = useCallback((next: Box) => {
        boxRef.current = bounded(next);
        if (frame.current === null) frame.current = requestAnimationFrame(() => {
            frame.current = null;
            setBox(boxRef.current);
        });
    }, []);
    useEffect(() => () => {
        if (frame.current !== null) cancelAnimationFrame(frame.current);
        frame.current = null;
    }, []);

    const localPoint = useCallback((point: Point, current: Box) => {
        const rect = svg.current?.getBoundingClientRect();
        if (!rect || !rect.width || !rect.height) return null;
        const scale = Math.min(rect.width / current[2], rect.height / current[3]);
        return {
            x: current[0] + (point.x - rect.left - (rect.width - current[2] * scale) / 2) / scale,
            y: current[1] + (point.y - rect.top - (rect.height - current[3] * scale) / 2) / scale,
            scale,
        };
    }, []);

    const zoom = useCallback((factor: number, point?: Point) => {
        const current = boxRef.current;
        const width = clamp(current[2] * factor, initial[2] / 4, initial[2]);
        const height = width * initial[3] / initial[2];
        const anchor = point ? localPoint(point, current) : null;
        const rx = anchor ? (anchor.x - current[0]) / current[2] : .5;
        const ry = anchor ? (anchor.y - current[1]) / current[3] : .5;
        update([current[0] + (current[2] - width) * rx, current[1] + (current[3] - height) * ry, width, height]);
    }, [localPoint, update]);

    const pan = useCallback((dx: number, dy: number) => {
        const current = boxRef.current;
        const local = localPoint({ x: 0, y: 0 }, current);
        if (local) update([current[0] - dx / local.scale, current[1] - dy / local.scale, current[2], current[3]]);
    }, [localPoint, update]);

    useEffect(() => {
        const board = svg.current;
        if (!board) return;
        const wheel = (event: WheelEvent) => {
            // Normal wheel gestures keep scrolling the site. Browser zoom remains available.
            if (!(event.altKey && board.contains(document.activeElement))) return;
            event.preventDefault();
            const units = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? board.clientHeight : 1;
            zoom(Math.exp(clamp(event.deltaY * units, -140, 140) / 400), { x: event.clientX, y: event.clientY });
        };
        board.addEventListener('wheel', wheel, { passive: false });
        return () => board.removeEventListener('wheel', wheel);
    }, [live, zoom]);

    function pointerDown(event: React.PointerEvent<SVGSVGElement>) {
        if (event.pointerType === 'touch' && !touchExplore) { moved.current = false; return; }
        if (event.button !== 0) return;
        if (pointers.current.size >= 2) return;
        const point = { x: event.clientX, y: event.clientY };
        if (!pointers.current.size) { moved.current = false; start.current = point; }
        pointers.current.set(event.pointerId, point);
    }

    function pointerMove(event: React.PointerEvent<SVGSVGElement>) {
        const previous = pointers.current.get(event.pointerId);
        if (!previous) return;
        const next = { x: event.clientX, y: event.clientY };
        const others = [...pointers.current.entries()].filter(([key]) => key !== event.pointerId);
        if (others.length === 1) {
            moved.current = true;
            const other = others[0][1];
            const before = distance(previous, other), after = distance(next, other);
            const a = midpoint(previous, other), b = midpoint(next, other);
            if (before > 2 && after > 2) zoom(before / after, a);
            pan(b.x - a.x, b.y - a.y);
        } else if (!others.length) {
            if (!moved.current && start.current && distance(start.current, next) < 4) return;
            moved.current = true;
            pan(next.x - previous.x, next.y - previous.y);
        }
        pointers.current.set(event.pointerId, next);
        if (moved.current) {
            if (!event.currentTarget.hasPointerCapture(event.pointerId)) {
                try { event.currentTarget.setPointerCapture(event.pointerId); } catch { /* Pointer may have ended. */ }
            }
            event.preventDefault();
        }
    }

    function clearPointer(pointerId: number) {
        pointers.current.delete(pointerId);
        start.current = pointers.current.size ? [...pointers.current.values()][0] : null;
    }

    function pointerEnd(event: React.PointerEvent<SVGSVGElement>) {
        clearPointer(event.pointerId);
        if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId);
    }

    function keyboard(event: React.KeyboardEvent<SVGSVGElement>) {
        if (event.target !== event.currentTarget) return;
        const current = boxRef.current;
        const moves: Record<string, [number, number]> = { ArrowLeft: [-.09,0], ArrowRight: [.09,0], ArrowUp: [0,-.09], ArrowDown: [0,.09] };
        if (event.key in moves) {
            const [dx,dy] = moves[event.key];
            update([current[0] + current[2] * dx, current[1] + current[3] * dy, current[2], current[3]]);
        } else if (event.key === '+' || event.key === '=') zoom(.8);
        else if (event.key === '-') zoom(1.25);
        else if (event.key === 'Home' || event.key === '0') update(initial);
        else if (event.key === 'Escape') { setSelected(null); setTouchExplore(false); }
        else return;
        event.preventDefault();
    }

    function toggleSimulation() {
        pointers.current.clear();
        start.current = null;
        moved.current = false;
        setTouchExplore(false);
        setLive(value => !value);
        action.current?.focus({ preventScroll: true });
    }

    return (
        <section className="mk-explorer" aria-label={`Mokart hardware circuit ${version}`}
            onKeyDown={event => { if (live && event.key === 'Escape') toggleSimulation(); }}>
            <header className="mk-explorer-head">
                <div className="mk-explorer-heading"><span className="mk-explorer-eyebrow">Circuit explorer</span><span className="mk-explorer-version">{version}</span></div>
                <button ref={action} type="button" className="mk-explorer-live" aria-expanded={live} aria-controls={`${id}-content`} onClick={toggleSimulation}>
                    <span aria-hidden="true">{live ? '←' : '▶'}</span>{live ? 'Back to circuit' : 'Live simulation'}
                </button>
            </header>
            <div id={`${id}-content`} className={`mk-explorer-content${live ? ' is-live' : ''}`}>
                {live ? <div className="mk-explorer-simulation">
                    <iframe src={`https://zencircuitlab.com/embed/${encodeURIComponent(projectId)}`}
                        title={`Mokart ${version} live circuit simulation on Zen Circuit Lab`}
                        referrerPolicy="no-referrer"
                        sandbox="allow-scripts allow-same-origin allow-popups allow-popups-to-escape-sandbox" />
                    <details className="mk-explorer-fallback"><summary>Powered by Zen Circuit Lab · Having trouble loading?</summary><a href={`https://zencircuitlab.com/p/${encodeURIComponent(projectId)}`} target="_blank" rel="noopener noreferrer">Open the live simulator in a new tab</a></details>
                </div> : <>
                    <div className={`mk-explorer-board${touchExplore ? ' is-touch-active' : ''}`}>
                        <svg ref={svg} viewBox={box.join(' ')} preserveAspectRatio="xMidYMid meet" tabIndex={0}
                            role="group" aria-label="Interactive circuit drawing" aria-describedby={`${id}-instructions`}
                            onPointerDown={pointerDown} onPointerMove={pointerMove} onPointerUp={pointerEnd} onPointerCancel={pointerEnd} onLostPointerCapture={event => clearPointer(event.pointerId)}
                            onPointerLeave={event => { if (!event.currentTarget.hasPointerCapture(event.pointerId) && event.pointerType !== 'touch') pointerEnd(event); }}
                            onClickCapture={event => { if (moved.current && event.detail !== 0) { event.preventDefault(); event.stopPropagation(); moved.current = false; } }}
                            onDoubleClick={event => { if (!moved.current) zoom(.75, { x: event.clientX, y: event.clientY }); }}
                            onKeyDown={keyboard}>
                            <title>Mokart Build {version} wiring diagram</title>
                            <desc>Select a component to inspect its connections. The live simulator is available separately.</desc>
                            <rect x={box[0]} y={box[1]} width={box[2]} height={box[3]} fill="transparent" pointerEvents="all" aria-hidden="true" />
                            <Diagram selected={selected} onSelect={choose} />
                        </svg>
                        <div className="mk-explorer-view-tools">
                            <button className="mk-explorer-touch" type="button" aria-pressed={touchExplore} onClick={() => { pointers.current.clear(); start.current = null; moved.current = false; setTouchExplore(v => !v); }}>{touchExplore ? 'Done' : 'Pan / zoom'}</button>
                            {changed && <button type="button" onClick={() => { svg.current?.focus({ preventScroll: true }); update(initial); }}>Fit view</button>}
                        </div>
                    </div>
                    <p id={`${id}-instructions`} className="mk-explorer-instructions">
                        <span className="mk-explorer-desktop-hint">Select a component · Drag to move · Double-click to zoom</span>
                        <span className="mk-explorer-touch-hint">{touchExplore ? 'Drag or pinch the circuit · Done to scroll the page' : 'Tap a component or enable pan / zoom'}</span>
                        <span className="mk-explorer-key-hint">Focus circuit, then Alt + scroll to zoom. Keyboard: arrow keys to move, plus/minus to zoom, Home to fit, Escape to clear selection.</span>
                    </p>
                    <div className="mk-explorer-inspector">
                        <div className="mk-explorer-select">
                            <label htmlFor={`${id}-component`}>Inspect component</label>
                            <select id={`${id}-component`} value={selected ?? ''} onChange={event => setSelected(event.target.value || null)}>
                                <option value="">Choose a component</option>
                                {circuitParts.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
                            </select>
                        </div>
                        <div className="mk-explorer-info" aria-live="polite" aria-atomic="true">
                            {part ? <><strong>{part.label}</strong><p>{part.description}</p>{part.details.length > 0 && <ul>{part.details.map((detail, i) => <li key={i}>{detail}</li>)}</ul>}</> : <><strong>Build overview</strong><p>{diagramComponents.length} components · {circuitWires.length} physical wires</p><p className="mk-explorer-intro">Select a component to examine its connections.</p><div className="mk-explorer-legend" aria-label="Wire color legend"><span><i className="power" />Power</span><span><i className="ground" />Ground</span><span><i className="sda" />SDA</span><span><i className="scl" />SCL</span></div></>}
                        </div>
                    </div>
                    <p className="mk-explorer-source">Interactive wiring diagram · From the Build {version} published in Zen Circuit Lab</p>
                </>}
            </div>
        </section>
    );
}
