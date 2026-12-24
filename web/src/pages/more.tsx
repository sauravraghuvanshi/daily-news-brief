import { useMe } from '../lib/me.ts';
import { Link } from '../lib/router.tsx';
import { MORE } from '../ui/navigation.tsx';
import { Page } from '../ui/parts.tsx';
import '../styles/pages.css';

/** On phones, the way to everything that isn't in the bottom bar. */
export default function MorePage() {
  const { owner } = useMe();
  return (
    <Page title="More">
      <ul className="more">
        {MORE.filter((item) => owner || !item.owner).map((item) => (
          <li key={item.to}>
            <Link to={item.to}>
              <b>{item.name}</b>
              <span>{item.about}</span>
            </Link>
          </li>
        ))}
      </ul>
    </Page>
  );
}
