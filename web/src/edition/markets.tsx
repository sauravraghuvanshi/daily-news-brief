/** How each market closed, and what named analysts said about shares. The views are theirs, and the page says so. */

import { dayMonth } from '../lib/dates.ts';
import { useMe } from '../lib/me.ts';
import { Link } from '../lib/router.tsx';
import type { Call, Edition, MarketClose } from '../types.ts';
import { Away } from '../ui/parts.tsx';
import { Prose } from '../ui/prose.tsx';

const SIDE: Record<Call['side'], string> = { buy: 'Buy', sell: 'Sell', hold: 'Hold', watch: 'Watch' };

export function Markets({ edition }: { edition: Edition }) {
  const { owner } = useMe();
  const { markets = [], calls = [] } = edition;
  if (markets.length + calls.length === 0) return null;
  return (
    <section className="markets" id="markets" aria-labelledby="markets-title">
      <h2 id="markets-title" tabIndex={-1}>
        The markets
      </h2>
      {markets.map((market) => (
        <Close key={market.place} market={market} />
      ))}
      {calls.length > 0 && (
        <>
          <h3>Stocks to watch</h3>
          <p className="help">What named analysts and brokers said. It&rsquo;s their view, not advice from this brief.</p>
          <ul className="calls" aria-label="Stocks to watch">
            {calls.map((call) => (
              <li key={call.stock + call.by}>
                <h4>
                  {call.stock} <span className="call-side">{SIDE[call.side]}</span>
                </h4>
                <p>
                  <Prose>{call.said}</Prose> <Prose>{call.why}</Prose>
                </p>
                <p className="small">
                  {call.by}
                  {call.said_on && `, ${dayMonth(call.said_on)}`}. <Away href={call.url}>{call.publisher}</Away>
                </p>
              </li>
            ))}
          </ul>
          {owner && (
            <p className="small">
              To see your own shares first, add their names under Markets in <Link to="/taste">Interests</Link>.
            </p>
          )}
        </>
      )}
    </section>
  );
}

function Close({ market }: { market: MarketClose }) {
  return (
    <div className="market-close">
      <h3>{market.place === 'US' ? 'United States' : market.place}</h3>
      <table>
        <caption className="unseen">{market.as_of}</caption>
        <tbody>
          {market.indices.map((index) => (
            <tr key={index.name}>
              <th scope="row">{index.name}</th>
              <td>
                {index.level} <span>{index.change}</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {market.why && (
        <p>
          <Prose>{market.why}</Prose>
        </p>
      )}
      <p className="small">
        {market.as_of}.{' '}
        {market.sources.map((source, n) => (
          <span key={source.url}>
            {n > 0 && ', '}
            <Away href={source.url}>{source.publisher}</Away>
          </span>
        ))}
      </p>
    </div>
  );
}
