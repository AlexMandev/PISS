import { getLiveOrders } from '../../api/rest';
import type { LiveOrder } from '../../api/types';
import { AsyncContent, Badge, Card } from '../../components/ui';
import { usePolling } from '../../hooks/usePolling';
import { fmtTime } from '../../lib/format';
import { labelOf, ORDER_STATE, REJECT_REASON } from '../../lib/labels';

const ORDERS_POLL_MS = 10_000;
const ORDERS_LIMIT = 30;

export function LiveOrdersCard() {
  const orders = usePolling((signal) => getLiveOrders(ORDERS_LIMIT, signal), [], { intervalMs: ORDERS_POLL_MS });
  return (
    <Card title="Последни поръчки">
      <AsyncContent state={orders} loadingLabel="Зареждане на поръчките…">
        {(list) =>
          list.length === 0 ? <p className="muted">Все още няма поръчки.</p> : <OrderList orders={list} />
        }
      </AsyncContent>
    </Card>
  );
}

function OrderList({ orders }: { orders: LiveOrder[] }) {
  return (
    <ul className="order-list">
      {orders.map((order) => {
        const state = ORDER_STATE[order.state] ?? { label: order.state, tone: 'neutral' as const };
        return (
          <li key={order.id} className="order">
            <span className="order__time">{fmtTime(order.created_at)}</span>
            <span className="order__route">
              {order.pickup_name ?? 'Неизвестен обект'} → {order.locker_code ?? '—'}
              {order.drone_code && <span className="muted"> · {order.drone_code}</span>}
              {order.state === 'rejected' && order.reason && (
                <span className="muted"> · {labelOf(REJECT_REASON, order.reason)}</span>
              )}
            </span>
            <Badge tone={state.tone}>{state.label}</Badge>
          </li>
        );
      })}
    </ul>
  );
}
