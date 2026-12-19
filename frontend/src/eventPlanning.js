
/**
 * Event surplus estimation utilities.
 *
 * Estimates are based entirely on donor-provided assumptions.
 * They are not machine-learning predictions or confirmed surplus.
 */

function toFiniteNumber(value, fieldName) {
    if (
        value === null ||
        value === undefined ||
        (typeof value === 'string' && value.trim() === '')
    ) {
        throw new Error(`${fieldName} is required.`);
    }

    const number = Number(value);

    if (!Number.isFinite(number)) {
        throw new Error(`${fieldName} must be a valid number.`);
    }

    return number;
}

/**
 * Calculate low, base and high surplus estimates.
 *
 * @param {Object} inputs
 * @param {number|string} inputs.preparedServings
 * @param {number|string} inputs.lowPercent
 * @param {number|string} inputs.basePercent
 * @param {number|string} inputs.highPercent
 *
 * @returns {Object} Three estimates with their percentages.
 */
export function estimateSurplus({
    preparedServings,
    lowPercent,
    basePercent,
    highPercent
} = {}) {
    const servings = toFiniteNumber(
        preparedServings,
        'Expected prepared servings'
    );

    const low = toFiniteNumber(lowPercent, 'Low surplus percentage');
    const base = toFiniteNumber(basePercent, 'Base surplus percentage');
    const high = toFiniteNumber(highPercent, 'High surplus percentage');

    if (!Number.isInteger(servings) || servings <= 0) {
        throw new Error('Expected prepared servings must be a positive integer.');
    }

    for (const [name, percentage] of [
        ['Low', low],
        ['Base', base],
        ['High', high]
    ]) {
        if (percentage < 0 || percentage > 100) {
            throw new Error(`${name} surplus percentage must be between 0 and 100.`);
        }
    }

    if (!(low <= base && base <= high)) {
        throw new Error(
            'Surplus percentages must follow the order: low ≤ base ≤ high.'
        );
    }

    return {
        low: {
            percentage: low,
            servings: Math.floor((servings * low) / 100)
        },
        base: {
            percentage: base,
            servings: Math.floor((servings * base) / 100)
        },
        high: {
            percentage: high,
            servings: Math.floor((servings * high) / 100)
        }
    };
}
