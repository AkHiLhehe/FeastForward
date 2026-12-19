
import React, { useState } from 'react';
import { estimateSurplus } from './eventPlanning.js';
import './event-planner.css';

const EVENT_TYPES = [
    'Wedding',
    'Community meal',
    'Hotel / Catering',
    'Festival',
    'Other'
];

const FOOD_CATEGORIES = [
    'Rice and rice dishes',
    'Bread and bakery',
    'Vegetarian meals',
    'Non-vegetarian meals',
    'Snacks',
    'Desserts',
    'Mixed food',
    'Other'
];

function getTodayDate() {
    const today = new Date();
    const year = today.getFullYear();
    const month = String(today.getMonth() + 1).padStart(2, '0');
    const day = String(today.getDate()).padStart(2, '0');

    return `${year}-${month}-${day}`;
}

export default function EventPlanner() {
    const [form, setForm] = useState({
        eventType: 'Wedding',
        eventDate: '',
        foodCategory: 'Mixed food',
        preparedServings: '',
        lowPercent: '10',
        basePercent: '15',
        highPercent: '20',
        notes: ''
    });

    const [estimate, setEstimate] = useState(null);
    const [error, setError] = useState('');

    function updateField(event) {
        const { name, value } = event.target;

        setForm((previous) => ({
            ...previous,
            [name]: value
        }));

        setError('');
        setEstimate(null);
    }

    function handleSubmit(event) {
        event.preventDefault();
        setError('');
        setEstimate(null);

        if (!form.eventDate) {
            setError('Please select the event date.');
            return;
        }

        if (form.eventDate < getTodayDate()) {
            setError('The event date cannot be in the past.');
            return;
        }

        try {
            const result = estimateSurplus({
                preparedServings: form.preparedServings,
                lowPercent: form.lowPercent,
                basePercent: form.basePercent,
                highPercent: form.highPercent
            });

            setEstimate(result);
        } catch (err) {
            setError(err.message || 'Unable to calculate the estimate.');
        }
    }

    function resetPlanner() {
        setForm({
            eventType: 'Wedding',
            eventDate: '',
            foodCategory: 'Mixed food',
            preparedServings: '',
            lowPercent: '10',
            basePercent: '15',
            highPercent: '20',
            notes: ''
        });

        setEstimate(null);
        setError('');
    }

    return (
        <div className="event-planner">
            <div className="event-planner-intro">
                <div>
                    <span className="event-planner-eyebrow">
                        PLAN AHEAD
                    </span>

                    <h2>Event Surplus Planner</h2>

                    <p>
                        Estimate how much food may remain after your event
                        so you can prepare for timely collection and redistribution.
                    </p>
                </div>
            </div>

            <form className="event-planner-form" onSubmit={handleSubmit}>
                <section className="event-planner-section">
                    <div className="event-planner-section-heading">
                        <span className="event-planner-step">01</span>
                        <div>
                            <h3>Event details</h3>
                            <p>Tell us about the event you're planning.</p>
                        </div>
                    </div>

                    <div className="event-planner-grid">
                        <label className="event-planner-field">
                            <span>Event type</span>
                            <select
                                name="eventType"
                                value={form.eventType}
                                onChange={updateField}
                            >
                                {EVENT_TYPES.map((type) => (
                                    <option key={type} value={type}>
                                        {type}
                                    </option>
                                ))}
                            </select>
                        </label>

                        <label className="event-planner-field">
                            <span>Event date</span>
                            <input
                                type="date"
                                name="eventDate"
                                min={getTodayDate()}
                                value={form.eventDate}
                                onChange={updateField}
                                required
                            />
                        </label>

                        <label className="event-planner-field">
                            <span>Food category</span>
                            <select
                                name="foodCategory"
                                value={form.foodCategory}
                                onChange={updateField}
                            >
                                {FOOD_CATEGORIES.map((category) => (
                                    <option key={category} value={category}>
                                        {category}
                                    </option>
                                ))}
                            </select>
                        </label>

                        <label className="event-planner-field">
                            <span>Expected prepared servings</span>
                            <input
                                type="number"
                                name="preparedServings"
                                min="1"
                                step="1"
                                placeholder="e.g. 500"
                                value={form.preparedServings}
                                onChange={updateField}
                                required
                            />
                        </label>
                    </div>

                    <label className="event-planner-field event-planner-notes">
                        <span>Additional notes (optional)</span>
                        <textarea
                            name="notes"
                            value={form.notes}
                            onChange={updateField}
                            placeholder="Add any useful information about the event..."
                            rows="3"
                        />
                    </label>
                </section>

                <section className="event-planner-section">
                    <div className="event-planner-section-heading">
                        <span className="event-planner-step">02</span>
                        <div>
                            <h3>Estimate possible surplus</h3>
                            <p>
                                Enter your assumptions. These percentages are
                                estimates supplied by you, not predictions from an AI model.
                            </p>
                        </div>
                    </div>

                    <div className="event-planner-grid event-planner-percentage-grid">
                        <label className="event-planner-field">
                            <span>Low estimate (%)</span>
                            <input
                                type="number"
                                name="lowPercent"
                                min="0"
                                max="100"
                                step="any"
                                value={form.lowPercent}
                                onChange={updateField}
                            />
                            <small>Optimistic scenario</small>
                        </label>

                        <label className="event-planner-field">
                            <span>Base estimate (%)</span>
                            <input
                                type="number"
                                name="basePercent"
                                min="0"
                                max="100"
                                step="any"
                                value={form.basePercent}
                                onChange={updateField}
                            />
                            <small>Your expected scenario</small>
                        </label>

                        <label className="event-planner-field">
                            <span>High estimate (%)</span>
                            <input
                                type="number"
                                name="highPercent"
                                min="0"
                                max="100"
                                step="any"
                                value={form.highPercent}
                                onChange={updateField}
                            />
                            <small>Higher-surplus scenario</small>
                        </label>
                    </div>

                    <div className="event-planner-form-actions">
                        <button type="submit" className="event-planner-primary">
                            Calculate surplus estimate
                        </button>

                        <button
                            type="button"
                            className="event-planner-secondary"
                            onClick={resetPlanner}
                        >
                            Reset
                        </button>
                    </div>

                    {error && (
                        <div className="event-planner-error" role="alert">
                            {error}
                        </div>
                    )}
                </section>
            </form>

            {estimate && (
                <section className="event-planner-results" aria-live="polite">
                    <div className="event-planner-results-heading">
                        <div>
                            <span className="event-planner-eyebrow">
                                YOUR PLANNING ESTIMATE
                            </span>
                            <h3>Potential surplus after the event</h3>
                            <p>
                                {form.eventType} · {form.foodCategory} · {form.eventDate}
                            </p>
                        </div>
                    </div>

                    <div className="event-planner-result-grid">
                        <div className="event-planner-result-card">
                            <span>Low estimate</span>
                            <strong>{estimate.low.servings.toLocaleString('en-IN')}</strong>
                            <small>{estimate.low.percentage}% of prepared servings</small>
                        </div>

                        <div className="event-planner-result-card event-planner-result-base">
                            <span>Base estimate</span>
                            <strong>{estimate.base.servings.toLocaleString('en-IN')}</strong>
                            <small>{estimate.base.percentage}% of prepared servings</small>
                        </div>

                        <div className="event-planner-result-card">
                            <span>High estimate</span>
                            <strong>{estimate.high.servings.toLocaleString('en-IN')}</strong>
                            <small>{estimate.high.percentage}% of prepared servings</small>
                        </div>
                    </div>

                    <div className="event-planner-range">
                        <strong>
                            Estimated range: {estimate.low.servings.toLocaleString('en-IN')}
                            {' – '}
                            {estimate.high.servings.toLocaleString('en-IN')} servings
                        </strong>
                        <p>
                            These are planning scenarios based on your assumptions.
                            Actual surplus must be measured after the event.
                        </p>
                    </div>

                    <div className="event-planner-checklist">
                        <h3>Prepare for collection</h3>
                        <p>
                            After the event, confirm these details before listing
                            any food for redistribution.
                        </p>

                        <ul>
                            <li>Confirm the actual number of surplus servings.</li>
                            <li>Record when the food was prepared.</li>
                            <li>Set a realistic pickup deadline.</li>
                            <li>Record storage and handling conditions.</li>
                            <li>Check that the food is safe and suitable for redistribution.</li>
                        </ul>
                    </div>

                    <div className="event-planner-disclaimer">
                        <strong>Planning only — no donation has been created.</strong>
                        <p>
                            This estimate does not publish a listing, reserve food,
                            notify NGOs or schedule a collection. Create a donation
                            separately after confirming the actual surplus.
                        </p>
                    </div>
                </section>
            )}
        </div>
    );
}
