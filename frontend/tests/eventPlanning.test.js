
import test from 'node:test';
import assert from 'node:assert/strict';

import { estimateSurplus } from '../src/eventPlanning.js';

test('calculates low, base and high surplus estimates', () => {
    const result = estimateSurplus({
        preparedServings: 500,
        lowPercent: 10,
        basePercent: 15,
        highPercent: 20
    });

    assert.deepEqual(result, {
        low: { percentage: 10, servings: 50 },
        base: { percentage: 15, servings: 75 },
        high: { percentage: 20, servings: 100 }
    });
});

test('accepts numeric strings from form inputs', () => {
    const result = estimateSurplus({
        preparedServings: '500',
        lowPercent: '10',
        basePercent: '15',
        highPercent: '20'
    });

    assert.equal(result.base.servings, 75);
});

test('rounds estimates down to whole servings', () => {
    const result = estimateSurplus({
        preparedServings: 101,
        lowPercent: 10,
        basePercent: 15,
        highPercent: 20
    });

    assert.equal(result.low.servings, 10);
    assert.equal(result.base.servings, 15);
    assert.equal(result.high.servings, 20);
});

test('allows zero surplus percentages', () => {
    const result = estimateSurplus({
        preparedServings: 100,
        lowPercent: 0,
        basePercent: 0,
        highPercent: 0
    });

    assert.equal(result.low.servings, 0);
    assert.equal(result.base.servings, 0);
    assert.equal(result.high.servings, 0);
});

test('rejects zero prepared servings', () => {
    assert.throws(
        () => estimateSurplus({
            preparedServings: 0,
            lowPercent: 10,
            basePercent: 15,
            highPercent: 20
        }),
        /positive integer/
    );
});

test('rejects negative prepared servings', () => {
    assert.throws(
        () => estimateSurplus({
            preparedServings: -100,
            lowPercent: 10,
            basePercent: 15,
            highPercent: 20
        }),
        /positive integer/
    );
});

test('rejects decimal prepared servings', () => {
    assert.throws(
        () => estimateSurplus({
            preparedServings: 100.5,
            lowPercent: 10,
            basePercent: 15,
            highPercent: 20
        }),
        /positive integer/
    );
});

test('rejects missing prepared servings', () => {
    assert.throws(
        () => estimateSurplus({
            lowPercent: 10,
            basePercent: 15,
            highPercent: 20
        }),
        /required/
    );
});

test('rejects percentages outside the 0 to 100 range', () => {
    assert.throws(
        () => estimateSurplus({
            preparedServings: 500,
            lowPercent: 10,
            basePercent: 15,
            highPercent: 101
        }),
        /between 0 and 100/
    );
});

test('rejects percentages in the wrong order', () => {
    assert.throws(
        () => estimateSurplus({
            preparedServings: 500,
            lowPercent: 20,
            basePercent: 15,
            highPercent: 25
        }),
        /low ≤ base ≤ high/
    );
});

test('rejects blank percentage inputs', () => {
    assert.throws(
        () => estimateSurplus({
            preparedServings: 500,
            lowPercent: '',
            basePercent: 15,
            highPercent: 20
        }),
        /required/
    );
});
