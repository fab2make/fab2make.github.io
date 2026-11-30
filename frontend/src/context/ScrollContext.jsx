// src/context/ScrollContext.jsx

import React from 'react';

export const ScrollContext = React.createContext({
  scrollableContainerRef: { current: null },
});