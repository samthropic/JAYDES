import { useEffect, useState } from 'react';

const API_URL =
  import.meta.env.VITE_API_URL || 'https://samthropic.pythonanywhere.com';
const STATES_ENDPOINT = `${API_URL}/states`;

function App() {
  const [states, setStates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetch(STATES_ENDPOINT)
      .then((response) => {
        if (!response.ok) {
          throw new Error(`Server returned ${response.status}`);
        }
        return response.json();
      })
      .then((data) => setStates(data['States:']))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <main>
      <h1>States</h1>
      <p className="source">Data from {STATES_ENDPOINT}</p>
      {loading && <p>Loading...</p>}
      {error && <p className="error">Could not load states: {error}</p>}
      {!loading && !error && (
        <table>
          <thead>
            <tr>
              <th>Code</th>
              <th>Name</th>
              <th>Capital</th>
              <th>Population</th>
              <th>Region</th>
            </tr>
          </thead>
          <tbody>
            {states.map((state) => (
              <tr key={state.id}>
                <td>{state.id}</td>
                <td>{state.name}</td>
                <td>{state.capital}</td>
                <td>{state.population.toLocaleString()}</td>
                <td>{state.region_id}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </main>
  );
}

export default App;
