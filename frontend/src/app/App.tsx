// Main App component

import { RouterProvider } from 'react-router-dom';
import { router } from './routes';
import './index.css'; // Tailwind styles

function App() {
  return <RouterProvider router={router} />;
}

export default App;
