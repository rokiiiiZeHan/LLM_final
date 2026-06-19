import { TrackingCard } from "./TrackingCard.jsx";

export function Dashboard({ cards, includeArchived, onRefresh, onArchive, onUpdate, onCreate, busyCardId }) {
  return (
    <section className="dashboardPane">
      <div className="sectionHeader">
        <div>
          <p className="eyebrow">Records</p>
          <h2>{includeArchived ? "All cards" : "Current tracked information"}</h2>
        </div>
        <span>{cards.length} cards</span>
      </div>

      {cards.length === 0 ? (
        <div className="emptyState">
          <strong>No tracked records yet</strong>
          <p>Open the planner when you want to add a new card. The workspace stays focused on records by default.</p>
          <button type="button" className="secondaryButton" onClick={onCreate}>
            Create first card
          </button>
        </div>
      ) : (
        <div className="cardGrid">
          {cards.map((card) => (
            <TrackingCard
              key={card.card_id}
              card={card}
              onRefresh={onRefresh}
              onArchive={onArchive}
              onUpdate={onUpdate}
              busy={busyCardId === card.card_id}
            />
          ))}
        </div>
      )}
    </section>
  );
}
