import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import ZenCircuitView, { hardwareBuild, zenViewScale } from './ZenCircuitView';

describe('Zen focus integration', () => {
    let root, host, callback;
    let originalObserver;
    beforeEach(() => {
        jest.useFakeTimers();
        globalThis.IS_REACT_ACT_ENVIRONMENT = true;
        originalObserver = globalThis.IntersectionObserver;
        globalThis.IntersectionObserver = class {
            constructor(cb) { callback = cb; }
            observe() {}
            disconnect() {}
        };
        host = document.createElement('div');
        document.body.appendChild(host);
        root = createRoot(host);
        act(() => root.render(<ZenCircuitView />));
    });
    afterEach(() => {
        act(() => root.unmount());
        host.remove();
        globalThis.IntersectionObserver = originalObserver;
        jest.useRealTimers();
    });
    const intersect = isIntersecting => act(() => callback([{ isIntersecting }]));

    test('loads only the genuine Zen project when near the viewport', () => {
        expect(hardwareBuild).toEqual({ version: 'V1', projectId: '3jah6vipwr' });
        expect(host.querySelector('iframe')).toBeNull();
        intersect(true);
        expect(host.querySelectorAll('iframe')).toHaveLength(1);
        const iframe = host.querySelector('iframe');
        expect(iframe.getAttribute('src')).toBe('https://zencircuitlab.com/embed/3jah6vipwr');
        expect(iframe.getAttribute('width')).toBe('1600');
        expect(iframe.getAttribute('height')).toBe('1300');
        expect(iframe.getAttribute('sandbox')).not.toContain('allow-top-navigation');
        expect(iframe.getAttribute('referrerpolicy')).toBe('no-referrer');
        expect(host.querySelector('svg')).toBeNull();
    });

    test('retains a single instance on short scrolls and releases it after 45 seconds away', () => {
        intersect(true);
        const frame = host.querySelector('iframe');
        intersect(false);
        act(() => jest.advanceTimersByTime(44_999));
        expect(host.querySelector('iframe')).toBe(frame);
        intersect(true);
        act(() => jest.advanceTimersByTime(1_000));
        expect(host.querySelector('iframe')).toBe(frame);
        intersect(false);
        act(() => jest.advanceTimersByTime(45_000));
        expect(host.querySelector('iframe')).toBeNull();
        intersect(true);
        expect(host.querySelectorAll('iframe')).toHaveLength(1);
        expect(host.querySelector('iframe')).not.toBe(frame);
    });

    test('resets the actual simulator without creating duplicate instances', () => {
        intersect(true);
        const frame = host.querySelector('iframe');
        act(() => host.querySelector('button').dispatchEvent(new MouseEvent('click', { bubbles: true })));
        expect(host.querySelectorAll('iframe')).toHaveLength(1);
        expect(host.querySelector('iframe')).not.toBe(frame);
        expect(host.querySelector('a')).toBeNull();
    });

    test('keeps only the interaction hint and reset control outside the loaded simulator', () => {
        intersect(true);
        act(() => host.querySelector('iframe').dispatchEvent(new Event('load')));
        expect(host.textContent.trim()).toBe('Drag to pan · Scroll or pinch to zoomReset circuit');
        expect(host.querySelectorAll('button')).toHaveLength(1);
        expect(host.querySelector('a')).toBeNull();
    });

    test('fixed virtual viewport is scaled responsively, not stretched or reflowed', () => {
        expect(zenViewScale(510)).toBeCloseTo(510 / 1160);
        expect(zenViewScale(320)).toBeCloseTo(320 / 1160);
        expect(zenViewScale(1200)).toBe(0.44);
        expect(zenViewScale(0)).toBeGreaterThan(0);
    });
});
