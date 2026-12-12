import { useEffect, useState } from 'react';

// Prosty router oparty na hashu: #/ , #/plan , #/result , #/plan-view/<id>
export function navigate(path) {
  window.location.hash = path.startsWith('/') ? path : '/' + path;
  window.scrollTo(0, 0);
}

function current() {
  const h = window.location.hash.replace(/^#/, '') || '/';
  const [path, ...rest] = h.split('/').filter(Boolean);
  return { path: path || '', params: rest };
}

export function useRoute() {
  const [route, setRoute] = useState(current);
  useEffect(() => {
    const on = () => setRoute(current());
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);
  return route;
}
