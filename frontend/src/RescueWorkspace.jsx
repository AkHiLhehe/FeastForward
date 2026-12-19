
import React, { useEffect, useState } from 'react';
import './rescue.css';

const formatDate = value => {
    if (!value) return 'Not available';

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? 'Not available'
        : date.toLocaleString();
};

const formatNumber = value =>
    Number(value ?? 0).toLocaleString();

export default function RescueWorkspace({ call }) {
    const [overview, setOverview] = useState(null);
    const [selectedId, setSelectedId] = useState('');
    const [plan, setPlan] = useState(null);

    const [loading, setLoading] = useState(true);
    const [planning, setPlanning] = useState(false);
    const [error, setError] = useState('');

    async function loadOverview() {
        setLoading(true);
        setError('');
        setPlan(null);

        try {
            const result = await call('/rescue/overview');
            const donations = result?.donations ?? [];

            setOverview(result);
            setSelectedId(current =>
                donations.some(item => item.donation_id === current)
                    ? current
                    : donations[0]?.donation_id ?? ''
            );
        } catch (err) {
            setError(err.message || 'Unable to load rescue overview.');
            setOverview(null);
            setSelectedId('');
        } finally {
            setLoading(false);
        }
    }

    useEffect(() => {
        loadOverview();
    }, []);

    async function generatePlan() {
        if (!selectedId) return;

        setPlanning(true);
        setError('');
        setPlan(null);

        try {
            const result = await call(
                `/rescue/${encodeURIComponent(selectedId)}/plan`
            );

            setPlan(result);
        } catch (err) {
            setError(err.message || 'Unable to generate a rescue plan.');
        } finally {
            setPlanning(false);
        }
    }

    const donations = overview?.donations ?? [];

    const selectedDonation = donations.find(
        item => item.donation_id === selectedId
    );

    if (loading) {
        return (
            <section className="panel rescue-workspace">
                <p>Loading Rescue Command Centre...</p>
            </section>
        );
    }

    return (
        <section className="panel rescue-workspace">
            <div className="rescue-header">
                <div>
                    <h2>Rescue Command Centre</h2>
                    <p>
                        Explore feasible NGO capacity and plan how available food
                        could be distributed.
                    </p>
                </div>

                <button
                    type="button"
                    className="secondary"
                    onClick={loadOverview}
                    disabled={planning}
                >
                    Refresh
                </button>
            </div>

            {error && (
                <div className="alert" role="alert">
                    {error}
                </div>
            )}

            <div className="rescue-notice">
                <strong>Recommendation only</strong>
                <p>
                    Suggested allocations do not reserve NGO capacity, create
                    claims, schedule pickups or change donation status.
                    Confirm availability before making arrangements.
                </p>
            </div>
            {overview?.truncated && (
                <div className="alert" role="status">
                    Showing the first 100 active donations. Refresh or review
                    your donation list to check the remaining records.
                </div>
            )}

            {!donations.length ? (
                <div className="empty">
                    <h3>No active donations to plan</h3>
                    <p>
                        Rescue recommendations appear here when you have
                        available, unexpired donations.
                    </p>
                </div>
            ) : (
                <>
                    <div className="rescue-donation-list">
                        <h3>Your available donations</h3>

                        {donations.map(item => (
                            <button
                                type="button"
                                key={item.donation_id}
                                className={`rescue-donation-card ${selectedId === item.donation_id ? 'selected' : ''
                                    }`}
                                onClick={() => {
                                    setSelectedId(item.donation_id);
                                    setPlan(null);
                                    setError('');
                                }}
                            >
                                <strong>{item.food_name}</strong>
                                <span>{item.category}</span>
                                <span>
                                    {formatNumber(item.servings)} servings
                                </span>
                                <span>
                                    Deadline: {formatDate(item.deadline)}
                                </span>

                                <div className="rescue-card-stats">
                                    <span>
                                        Whole-batch eligible: {item.whole_batch_eligible}
                                    </span>
                                    <span>
                                        Suggested coverage: {formatNumber(item.covered)}
                                    </span>
                                    <span>
                                        Unallocated: {formatNumber(item.unallocated)}
                                    </span>
                                </div>

                                {item.reason && (
                                    <small>{item.reason}</small>
                                )}
                            </button>
                        ))}
                    </div>

                    {selectedDonation && (
                        <div className="rescue-plan-section">
                            <h3>Build a rescue recommendation</h3>

                            <p>
                                Selected donation: <strong>
                                    {selectedDonation.food_name}
                                </strong>
                            </p>

                            <button
                                type="button"
                                className="primary"
                                onClick={generatePlan}
                                disabled={planning}
                            >
                                {planning ? 'Calculating...' : 'Generate allocation plan'}
                            </button>
                        </div>
                    )}
                </>
            )}

            {plan && (
                <div className="rescue-results">
                    <h3>Suggested allocation</h3>

                    <div className="rescue-summary">
                        <div>
                            <strong>{formatNumber(plan.servings)}</strong>
                            <span>Total servings</span>
                        </div>

                        <div>
                            <strong>{formatNumber(plan.covered)}</strong>
                            <span>Suggested coverage</span>
                        </div>

                        <div>
                            <strong>{formatNumber(plan.unallocated)}</strong>
                            <span>Unallocated</span>
                        </div>

                        <div>
                            <strong>{formatNumber(plan.whole_batch_eligible)}</strong>
                            <span>Whole-batch eligible NGOs</span>
                        </div>
                    </div>

                    {!plan.data_complete && (
                        <div className="alert">
                            Some information is incomplete. Treat this recommendation
                            as provisional, not guaranteed coverage.
                        </div>
                    )}

                    <p className="rescue-generated">
                        Generated: {formatDate(plan.generated_at)}
                    </p>

                    <h4>Recommended NGO allocations</h4>

                    {plan.allocations?.length ? (
                        <div className="rescue-allocation-list">
                            {plan.allocations.map(item => (
                                <div className="rescue-allocation-row" key={item.ngo_id}>
                                    <div>
                                        <strong>{item.ngo_name}</strong>
                                        <span>
                                            {formatNumber(item.servings)} servings
                                            {item.winter_relief && (
                                                <span className="winter-relief-badge">
                                                    Winter Relief
                                                </span>
                                            )}
                                        </span>
                                    </div>

                                    <div>
                                        <span>Distance: {item.distance_km} km</span>
                                        <span>Estimated ETA: {item.eta_minutes} min</span>
                                        <span>
                                            Remaining capacity: {formatNumber(item.remaining_capacity)}
                                        </span>
                                    </div>
                                </div>
                            ))}
                        </div>
                    ) : (
                        <div className="empty">
                            No feasible NGO allocations were found.
                        </div>
                    )}

                    <h4>Excluded NGOs</h4>

                    {plan.exclusions?.length ? (
                        <ul>
                            {plan.exclusions.map(item => (
                                <li key={`${item.ngo_id}-${item.reason}`}>
                                    <strong>{item.ngo_name}</strong>: {item.reason}
                                </li>
                            ))}
                        </ul>
                    ) : (
                        <p>No NGO exclusions reported.</p>
                    )}

                    {plan.assumptions?.length > 0 && (
                        <>
                            <h4>Planning assumptions</h4>
                            <ul>
                                {plan.assumptions.map((item, index) => (
                                    <li key={index}>{item}</li>
                                ))}
                            </ul>
                        </>
                    )}

                    <p className="rescue-disclaimer">
                        This is a read-only planning recommendation. NGO capacity
                        is not reserved and no donation claim or pickup is created.
                        Recheck availability before coordinating collection.
                    </p>
                </div>
            )}
        </section>
    );
}
