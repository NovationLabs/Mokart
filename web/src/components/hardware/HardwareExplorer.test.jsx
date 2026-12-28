import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import HardwareExplorer from './HardwareExplorer';
import { breadboardContacts, circuitParts, circuitWires, diagramComponents, diagramViewBox, hardwareBuild, terminalPoint, wireRoute } from './circuitData';
const sourceEdges = [
    [17, 2, 15, 0, 'red'], [17, 3, 15, 1, 'black'], [9, 124, 9, 125, 'red'], [9, 174, 9, 175, 'black'],
    [9, 649, 9, 135, 'red'], [9, 659, 9, 186, 'black'], [9, 574, 9, 180, 'black'], [9, 564, 9, 129, 'red'],
    [9, 437, 9, 123, 'red'], [9, 428, 9, 173, 'black'], [41, 7, 14, 3, 'green'], [41, 8, 14, 2, 'blue'],
    [14, 3, 62, 3, 'green'], [14, 2, 62, 2, 'blue'],
];
test('V1 records preserve the 7 source components and all 14 physical wires', () => {
    const ids = new Map(diagramComponents.map(part => [part.id, part.sourceId]));
    expect(hardwareBuild).toEqual({ version: 'V1', projectId: '3jah6vipwr' });
    expect(diagramComponents.map(part => part.sourceId)).toEqual([9, 17, 41, 14, 62, 16, 15]);
    expect(circuitWires.map(wire => [ids.get(wire.a.partId), wire.a.terminal, ids.get(wire.b.partId), wire.b.terminal, wire.sourceColor])).toEqual(sourceEdges);
    expect(breadboardContacts).toHaveLength(830);
    expect(circuitParts).toHaveLength(7);
    for (const wire of circuitWires) {
        const points = wireRoute(wire);
        expect(points[0]).toEqual(terminalPoint(wire.a));
        expect(points[points.length - 1]).toEqual(terminalPoint(wire.b));
        expect(points.flat().every(Number.isFinite)).toBe(true);
    }
});
test('the four I2C and supply nets are distinct in the physical topology', () => {
    const parents = new Map();
    const key = (id, pin) => id + ':' + pin;
    const find = (k) => {
        const parent = parents.get(k);
        if (!parent) {
            parents.set(k, k);
            return k;
        }
        if (parent === k)
            return k;
        const root = find(parent);
        parents.set(k, root);
        return root;
    };
    const union = (a, b) => parents.set(find(a), find(b));
    for (let i = 0; i < 200; i++)
        if (i % 25 !== 0)
            union(key(9, i), key(9, i - 1));
    for (let row = 0; row < 63; row++)
        for (let col = 0; col < 10; col++) {
            if (col !== 0 && col !== 5)
                union(key(9, 200 + row * 10 + col), key(9, 200 + row * 10 + col - 1));
        }
    const ids = new Map(diagramComponents.map(part => [part.id, part.sourceId]));
    for (const w of circuitWires)
        union(key(ids.get(w.a.partId), w.a.terminal), key(ids.get(w.b.partId), w.b.terminal));
    // Mechanical contacts with the breadboard, not additional wires.
    for (const [component, pin, contact] of [[41, 29, 649], [41, 28, 659], [14, 1, 564], [14, 0, 574], [62, 0, 437], [62, 1, 428]]) {
        union(key(component, pin), key(9, contact));
    }
    const nets = [
        [[41, 29], [14, 1], [62, 0]], [[41, 28], [14, 0], [62, 1]],
        [[41, 7], [14, 3], [62, 3]], [[41, 8], [14, 2], [62, 2]],
    ];
    const roots = nets.map(net => {
        const set = new Set(net.map(([id, pin]) => find(key(id, pin))));
        expect(set.size).toBe(1);
        return [...set][0];
    });
    expect(new Set(roots).size).toBe(4);
});
describe('native hardware explorer', () => {
    let host;
    let root;
    beforeEach(() => {
        jest.useFakeTimers();
        globalThis.IS_REACT_ACT_ENVIRONMENT = true;
        host = document.createElement('div');
        document.body.appendChild(host);
        root = createRoot(host);
        act(() => root.render(<HardwareExplorer />));
    });
    afterEach(() => {
        act(() => root.unmount());
        host.remove();
        jest.useRealTimers();
    });
    const click = (el) => act(() => {
        el.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    });
    const keyboard = (target, keyName) => act(() => {
        target.dispatchEvent(new KeyboardEvent('keydown', { key: keyName, bubbles: true }));
        jest.advanceTimersByTime(32);
    });
    test('does not mount or link a third-party resource by default', () => {
        expect(host.querySelector('iframe')).toBeNull();
        expect(host.querySelector('[src*="zencircuitlab"],[href*="zencircuitlab"]')).toBeNull();
        expect(host.textContent).toContain('Interactive wiring diagram');
        expect(host.querySelector('select')?.options).toHaveLength(8);
    });
    test('component inspection displays real bus assignments', () => {
        const select = host.querySelector('select');
        act(() => {
            select.value = 'esp32';
            select.dispatchEvent(new Event('change', { bubbles: true }));
        });
        expect(host.querySelector('.mk-explorer-info')?.textContent).toContain('GPIO25 SDA');
        expect(host.querySelector('.mk-explorer-info')?.textContent).toContain('GPIO26 SCL');
        expect([...host.querySelectorAll('[data-wire-id][data-active=true]')].map(el => el.getAttribute('data-wire-id'))).toEqual(['wire-5', 'wire-6', 'wire-11', 'wire-12']);
    });
    test('keyboard zoom, move, and Home restore a bounded viewport', () => {
        const canvas = host.querySelector('.mk-explorer-board svg');
        keyboard(canvas, '+');
        expect(Number(canvas.getAttribute('viewBox').split(' ')[2])).toBeLessThan(diagramViewBox[2]);
        const zoomed = canvas.getAttribute('viewBox');
        keyboard(canvas, 'ArrowRight');
        expect(canvas.getAttribute('viewBox')).not.toEqual(zoomed);
        keyboard(canvas, 'Home');
        expect(canvas.getAttribute('viewBox')).toBe(diagramViewBox.join(' '));
    });
    test('explicit touch exploration supports pinch, pan, and pointer cancellation', () => {
        const canvas = host.querySelector('.mk-explorer-board svg');
        canvas.getBoundingClientRect = () => ({ left: 0, top: 0, width: 600, height: 410 });
        const captured = new Set();
        canvas.hasPointerCapture = id => captured.has(id);
        canvas.setPointerCapture = id => captured.add(id);
        canvas.releasePointerCapture = id => captured.delete(id);
        const pointer = (type, id, x, y) => act(() => {
            const event = new MouseEvent(type, { bubbles: true, button: 0, clientX: x, clientY: y });
            Object.defineProperties(event, { pointerId: { value: id }, pointerType: { value: 'touch' } });
            canvas.dispatchEvent(event);
            jest.advanceTimersByTime(32);
        });
        const touchToggle = host.querySelector('.mk-explorer-touch');
        click(touchToggle);
        expect(touchToggle.getAttribute('aria-pressed')).toBe('true');
        pointer('pointerdown', 1, 250, 150);
        pointer('pointerdown', 2, 350, 150);
        pointer('pointermove', 2, 400, 150);
        const zoomed = canvas.getAttribute('viewBox').split(' ').map(Number);
        expect(zoomed[2]).toBeCloseTo(diagramViewBox[2] * 2 / 3, 4);
        pointer('pointerup', 2, 400, 150);
        pointer('pointermove', 1, 260, 160);
        const moved = canvas.getAttribute('viewBox').split(' ').map(Number);
        expect(moved[2]).toBeCloseTo(zoomed[2], 4);
        expect(moved[0]).not.toEqual(zoomed[0]);
        pointer('pointercancel', 1, 260, 160);
        pointer('pointermove', 1, 300, 200);
        expect(canvas.getAttribute('viewBox').split(' ').map(Number)).toEqual(moved);
        click(touchToggle);
        expect(touchToggle.getAttribute('aria-pressed')).toBe('false');
    });
    test('live simulation is explicit, exact, scoped and unmounted on return', () => {
        const toggle = host.querySelector('.mk-explorer-live');
        click(toggle);
        expect(host.querySelectorAll('iframe')).toHaveLength(1);
        const iframe = host.querySelector('iframe');
        expect(iframe.getAttribute('src')).toBe('https://zencircuitlab.com/embed/3jah6vipwr');
        expect(iframe.getAttribute('sandbox')).not.toContain('allow-top-navigation');
        expect(iframe.getAttribute('referrerpolicy')).toBe('no-referrer');
        expect(host.querySelector('.mk-explorer-board')).toBeNull();
        click(toggle);
        expect(host.querySelector('iframe')).toBeNull();
        expect(host.querySelector('.mk-explorer-board')).not.toBeNull();
        expect(document.activeElement).toBe(toggle);
    });
});
