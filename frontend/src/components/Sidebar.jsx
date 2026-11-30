// src/components/Sidebar.jsx

import React from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../context/AuthContext'; // 导入useAuth
import {
  HomeIcon,
  StarIcon,
  ChatBubbleLeftEllipsisIcon,
  UserCircleIcon,
  ArrowLeftOnRectangleIcon,
  ArrowRightOnRectangleIcon
} from '@heroicons/react/24/outline';
import clsx from 'clsx';

const Sidebar = () => {
  const { user, logout } = useAuth();

  const navigation = [
    { name: 'Explore', href: '/', icon: HomeIcon, show: 'always' },
    { name: 'Assistant', href: '/assistant', icon: ChatBubbleLeftEllipsisIcon, show: 'loggedIn' },
    { name: 'Collections', href: '/collections', icon: StarIcon, show: 'loggedIn' },
  ];

  return (
    <aside className="w-20 flex flex-col items-center flex-shrink-0 bg-white border-r border-slate-200">
      {/* <div className="flex-shrink-0 py-4">
        <div className="w-10 h-10 bg-slate-800 rounded-lg"></div>
      </div> */}

      <nav className="flex-grow flex flex-col items-center space-y-2 mt-6">
        {navigation.map((item) => {
          if (item.show === 'loggedIn' && !user) return null;
          return (
            <NavLink
              key={item.name}
              to={item.href}
              title={item.name}
              className={({ isActive }) =>
                clsx('p-3 rounded-lg transition-colors duration-200', {
                  'bg-slate-100 text-slate-900': isActive,
                  'text-gray-500 hover:bg-slate-100 hover:text-slate-900': !isActive,
                })
              }
            >
              <item.icon className="h-6 w-6" aria-hidden="true" />
            </NavLink>
          );
        })}
      </nav>

      <div className="flex-shrink-0 py-4 mb-4">
        {user ? (
          <div className="flex flex-col items-center space-y-2">
            <NavLink to="/profile" title="Profile">
              <img
                className="h-10 w-10 rounded-full object-cover mb-4"
                src={user.profile?.profile_image_url || 'https://placehold.co/100x100'}
                alt="Profile"
              />
            </NavLink>
            <button onClick={logout} title="Logout" className="text-gray-500 hover:text-slate-900 rounded-lg">
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor" className="size-6">
                <path strokeLinecap="round" strokeLinejoin="round" d="M8.25 9V5.25A2.25 2.25 0 0 1 10.5 3h6a2.25 2.25 0 0 1 2.25 2.25v13.5A2.25 2.25 0 0 1 16.5 21h-6a2.25 2.25 0 0 1-2.25-2.25V15m-3 0-3-3m0 0 3-3m-3 3H15" />
              </svg>

            </button>
          </div>
        ) : (
          <NavLink to="/login" title="Login" className="text-gray-500 hover:text-slate-900 rounded-lg">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor" className="size-6">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0 0 13.5 3h-6a2.25 2.25 0 0 0-2.25 2.25v13.5A2.25 2.25 0 0 0 7.5 21h6a2.25 2.25 0 0 0 2.25-2.25V15M12 9l-3 3m0 0 3 3m-3-3h12.75" />
            </svg>

          </NavLink>
        )}
      </div>
    </aside>
  );
};

export default Sidebar;