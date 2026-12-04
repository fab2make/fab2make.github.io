// src/pages/PaperList.jsx

import React, { useState, useEffect, useRef, useCallback, useContext, useLayoutEffect } from 'react';
import axios from 'axios';
import { API_BASE_URL } from '../config';
import PaperCard from '../components/PaperCard';
import { ScrollContext } from '../context/ScrollContext';
import SearchBar from '../components/SearchBar';

const SESSION_STORAGE_KEY = 'paper_list_state';
// New on every page load: the default feed is shuffled per visit but stays stable while scrolling.
const FEED_SEED = Math.random().toString(36).slice(2, 10);

// Send the saved login token with list requests so the feed can be personalized even
// before AuthContext has attached it to axios (the list loads first on a fresh page).
const authHeaders = () => {
    const token = localStorage.getItem('authToken');
    return token ? { Authorization: `Token ${token}` } : {};
};

function PaperList() {
    // --- States for data and loading ---
    const [papers, setPapers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState('');
    const [notice, setNotice] = useState('');
    const [nextPageUrl, setNextPageUrl] = useState(null);
    const [isLoadingMore, setIsLoadingMore] = useState(false);
    const [loadMoreError, setLoadMoreError] = useState(false);

    // --- States for Search, Sort, and Filter ---
    const [searchTerm, setSearchTerm] = useState('');
    // '' = default order: shuffled per visit, weighted toward the user's profile when logged in.
    const [sortOrder, setSortOrder] = useState('');
    const [activeFilters, setActiveFilters] = useState({});
    const [isAiSearchEnabled, setIsAiSearchEnabled] = useState(false);

    // --- 您的滚动恢复逻辑 (完全保留，不做任何修改) ---
    const [scrollTopToRestore, setScrollTopToRestore] = useState(null);
    const { scrollableContainerRef } = useContext(ScrollContext);
    const justRestored = useRef(false);
    const [restoring, setRestoring] = useState(false);
    const latestScrollTop = useRef(0);
    const papersRef = useRef(papers);
    const nextPageUrlRef = useRef(nextPageUrl);

    useEffect(() => {
        papersRef.current = papers;
        nextPageUrlRef.current = nextPageUrl;
    });

    useEffect(() => {
        const scrollContainer = scrollableContainerRef.current;
        if (!scrollContainer) return;
        const handleScroll = () => { latestScrollTop.current = scrollContainer.scrollTop; };
        scrollContainer.addEventListener('scroll', handleScroll, { passive: true });
        const handleMouseDown = (event) => {
            let targetElement = event.target;
            while (targetElement && targetElement.tagName !== 'A') {
                targetElement = targetElement.parentElement;
            }
            if (targetElement && targetElement.pathname.startsWith('/papers/')) {
                const stateToSave = {
                    papers: papersRef.current,
                    nextPageUrl: nextPageUrlRef.current,
                    scrollTop: latestScrollTop.current
                };
                if (stateToSave.papers && stateToSave.papers.length > 0) {
                    sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(stateToSave));
                }
            }
        };
        document.addEventListener('mousedown', handleMouseDown);
        return () => {
            scrollContainer.removeEventListener('scroll', handleScroll);
            document.removeEventListener('mousedown', handleMouseDown);
        };
    }, [scrollableContainerRef]);
    // --- 滚动恢复逻辑结束 ---

    // --- API 请求逻辑 ---
    const fetchPapers = useCallback(async (url, params, isNewSearch) => {
        if (isNewSearch) { setLoading(true); setPapers([]); }
        else { setIsLoadingMore(true); }
        setError('');
        setLoadMoreError(false);
        try {
            const response = await axios.get(url, { params, headers: authHeaders() });
            if (isNewSearch) setNotice(response.data.notice || '');
            const newPapers = response.data.results || [];
            setPapers(prev => isNewSearch ? newPapers : [...prev, ...newPapers]);
            setNextPageUrl(response.data.next);
        } catch (err) {
            console.error("Failed to fetch papers:", err);
            // A failed next page keeps what is already shown and offers a retry.
            if (isNewSearch) setError('Failed to load papers. Please try again later.');
            else setLoadMoreError(true);
        } finally {
            if (isNewSearch) { setLoading(false); }
            else { setIsLoadingMore(false); }
        }
    }, []);

    // --- 【核心修正 1/3】: 创建一个统一的、能被显式调用的搜索触发函数 ---
    // 它现在可以接收临时的、尚未更新到state的参数
    const executeSearch = useCallback((params = {}) => {
        const currentSearchTerm = params.searchTerm ?? searchTerm;
        const currentSortOrder = params.sortOrder ?? sortOrder;
        const currentFilters = params.activeFilters ?? activeFilters;
        const currentAiSearch = params.isAiSearchEnabled ?? isAiSearchEnabled;

        const formattedFilters = {};
        for (const category in currentFilters) {
            const formattedCategory = category.toLowerCase().replace(/ /g, '_');
            formattedFilters[formattedCategory] = currentFilters[category];
        }

        const apiParams = {
            search: currentSearchTerm,
            sort: currentSortOrder,
            filters: JSON.stringify(formattedFilters),
            is_ai_search: currentAiSearch,
            seed: FEED_SEED,
        };
        fetchPapers(`${API_BASE_URL}/api/papers/`, apiParams, true);
    }, [searchTerm, sortOrder, activeFilters, isAiSearchEnabled, fetchPapers]);

    // 初始加载或从Session恢复的Effect
    useEffect(() => {
        const savedStateJSON = sessionStorage.getItem(SESSION_STORAGE_KEY);
        if (savedStateJSON) {
            try {
                const savedState = JSON.parse(savedStateJSON);
                if (savedState.papers && savedState.papers.length > 0) {
                    setPapers(savedState.papers);
                    setNextPageUrl(savedState.nextPageUrl);
                    setScrollTopToRestore(savedState.scrollTop);
                    justRestored.current = true;
                    setRestoring(true);
                    setLoading(false);
                    sessionStorage.removeItem(SESSION_STORAGE_KEY);
                    return;
                }
            } catch (e) { console.error("恢复状态失败:", e); sessionStorage.removeItem(SESSION_STORAGE_KEY); }
        }
        // 初始加载时不带任何参数
        fetchPapers(`${API_BASE_URL}/api/papers/`, { seed: FEED_SEED }, true);
    }, [fetchPapers]);

    // 您的滚动恢复Effect (完全保留)
    useLayoutEffect(() => {
        if (scrollTopToRestore !== null && scrollableContainerRef.current) {
            const scrollNode = scrollableContainerRef.current;
            const targetScrollTop = scrollTopToRestore;
            setScrollTopToRestore(null);
            const attemptScroll = (retries = 10) => {
                if (scrollNode.scrollHeight - scrollNode.clientHeight >= targetScrollTop) {
                    scrollNode.scrollTop = targetScrollTop;
                    setTimeout(() => { justRestored.current = false; setRestoring(false); }, 500);
                    return;
                }
                if (retries > 0) {
                    requestAnimationFrame(() => attemptScroll(retries - 1));
                } else {
                    justRestored.current = false;
                    setRestoring(false);
                }
            };
            attemptScroll();
        }
    }, [papers, scrollTopToRestore, scrollableContainerRef]);

    // 无限滚动逻辑 (保持不变)
    const loadMorePapers = useCallback(() => {
        if (nextPageUrl) {
            fetchPapers(nextPageUrl, {}, false);
        }
    }, [nextPageUrl, fetchPapers]);

    // A sentinel below the list starts loading the next page ~800px before the user reaches
    // the bottom. It is re-armed whenever loading/restoring finishes, so a sentinel that is
    // already on screen (e.g. after returning from a paper page) still triggers a load.
    const observer = useRef();
    const sentinelRef = useCallback(node => {
        if (observer.current) observer.current.disconnect();
        if (!node || isLoadingMore || loadMoreError || restoring || !nextPageUrl) return;
        observer.current = new IntersectionObserver(entries => {
            if (entries[0].isIntersecting && !justRestored.current) loadMorePapers();
        }, { rootMargin: '800px 0px' });
        observer.current.observe(node);
    }, [isLoadingMore, loadMoreError, restoring, nextPageUrl, loadMorePapers]);

    // --- 【核心修正 2/3】: 移除自动搜索的useEffect ---
    // useEffect(() => { ... }, [sortOrder, activeFilters]); // <--- 这行已被删除

    // --- 【核心修正 3/3】: 创建新的、能显式触发搜索的Handler ---
    const handleSortChange = (picked) => {
        // Picking the active option again returns to the default order.
        const value = picked === sortOrder ? '' : picked;
        setSortOrder(value);
        executeSearch({ sortOrder: value });
    };

    const handleApplyFilters = (filters) => {
        setActiveFilters(filters);
        executeSearch({ activeFilters: filters }); // 应用后立即用新值搜索
    };

    const handleAiSearchToggle = () => {
        const newAiState = !isAiSearchEnabled;
        setIsAiSearchEnabled(newAiState);
        // 只更新排序状态，不触发搜索
        setSortOrder(newAiState ? 'relevance' : '');
    };

    const handleClearFilters = () => {
        setActiveFilters({}); // 1. 将筛选状态重置为空对象
        executeSearch({ activeFilters: {} }); // 2. 立即用空的筛选条件触发一次新搜索
    };


    const sortOptions = isAiSearchEnabled
        ? [{ value: 'relevance', label: 'Relevance' }, { value: 'latest', label: 'Latest' }, { value: 'earliest', label: 'Earliest' }]
        : [{ value: 'latest', label: 'Latest' }, { value: 'earliest', label: 'Earliest' }];

    if (loading) return <div className="text-center p-10">Loading...</div>;
    if (error) return <div className="text-center p-10 text-red-500">{error}</div>;

    return (
        <div className="min-h-screen grid grid-cols-12 bg-slate-50">
            <div className="col-span-1 hidden md:block"></div>
            <div className="col-span-12 md:col-span-10">
                <SearchBar
                    searchTerm={searchTerm}
                    onSearchChange={(e) => setSearchTerm(e.target.value)}
                    onSearchSubmit={executeSearch}
                    sortOptions={sortOptions}
                    currentSort={sortOrder}
                    onSortChange={handleSortChange}
                    onApplyFilters={handleApplyFilters}
                    isAiSearchEnabled={isAiSearchEnabled}
                    onAiSearchToggle={handleAiSearchToggle}
                    activeFilters={activeFilters}
                    onClearFilters={handleClearFilters}
                />
                <div className="p-6 md:p-8 space-y-8">
                    {notice && <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">{notice}</div>}
                    {papers.map(paper => <PaperCard key={paper.id} paper={paper} />)}
                    {nextPageUrl && <div ref={sentinelRef} aria-hidden="true" />}
                    {isLoadingMore && (
                        <div role="status" className="flex items-center justify-center gap-3 py-6 text-sm text-gray-500">
                            <span className="h-5 w-5 animate-spin rounded-full border-2 border-slate-300 border-t-slate-700" />
                            Loading more papers…
                        </div>
                    )}
                    {loadMoreError && (
                        <div className="flex items-center justify-center gap-3 py-6 text-sm text-red-600">
                            Couldn't load more papers.
                            <button onClick={loadMorePapers} className="rounded-md border border-red-300 px-3 py-1 hover:bg-red-50">Retry</button>
                        </div>
                    )}
                    {papers.length > 0 && !nextPageUrl && !loading && <p className="text-center py-4 text-gray-400 text-sm">You've reached the end.</p>}
                </div>
            </div>
            <div className="col-span-1 hidden md:block"></div>
        </div>
    );
}

export default PaperList;