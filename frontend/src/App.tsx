import { Box } from '@chakra-ui/react';
import { Routes, Route } from 'react-router-dom';
import { Navigation } from './components/Navigation';
import { Home } from './pages/Home';
import { Analysis } from './pages/Analysis';
import { History } from './pages/History';

export default function App() {
  return (
    <>
      <Navigation />
      <Box as="main">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/analysis" element={<Analysis />} />
          <Route path="/history" element={<History />} />
        </Routes>
      </Box>
    </>
  );
}
