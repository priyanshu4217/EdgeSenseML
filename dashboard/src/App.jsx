import { Link, NavLink, Route, Routes } from 'react-router';
import CheckPage from './CheckPage.jsx';
import History from './History.jsx';
import Machines from './Machines.jsx';
import ModelPage from './ModelPage.jsx';

export default function App() {
  return (
    <>
      <header className="site-header">
        <Link to="/" className="brand">
          <img src="/favicon.svg" alt="" width="24" height="24" /> EdgeSense ML
        </Link>
        <nav>
          <NavLink to="/" end>Machines</NavLink>
          <NavLink to="/check">Check a reading</NavLink>
          <NavLink to="/history">History</NavLink>
          <NavLink to="/model">Model and limits</NavLink>
        </nav>
      </header>
      <p className="demonstration">
        Demonstration. The model learned from synthetic data and was never tested on a real
        machine. <Link to="/model">What that means</Link>
      </p>
      <main>
        <Routes>
          <Route path="/" element={<Machines />} />
          <Route path="/check" element={<CheckPage />} />
          <Route path="/history" element={<History />} />
          <Route path="/model" element={<ModelPage />} />
          <Route path="*" element={<p>There is no such page. <Link to="/">Go to the machines</Link></p>} />
        </Routes>
      </main>
    </>
  );
}
