/**
 * Waiver filters hook for Feature 007.
 *
 * Manages filter state for waiver wire with URL synchronization.
 */

'use client';

import { useState, useEffect } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import type { FilterState } from '../types/dashboard';

/**
 * Hook that manages waiver wire filter state with URL synchronization.
 *
 * Filter state includes:
 * - positionFilter: Selected positions (e.g., ["QB", "RB"])
 * - teamFilter: Selected NFL teams (e.g., ["BUF", "KC"])
 * - availabilityFilter: Waiver/FreeAgent/All
 * - searchQuery: Player name search
 * - sortColumn: Column to sort by
 * - sortDirection: asc or desc
 * - currentPage: Current pagination page
 * - pageSize: Items per page
 *
 * @returns Filter state and update functions
 */
export function useWaiverFilters() {
  const searchParams = useSearchParams();
  const router = useRouter();

  // Initialize state from URL params or defaults
  const [filters, setFilters] = useState<FilterState>(() => ({
    positionFilter: searchParams.get('positions')?.split(',') || [],
    teamFilter: searchParams.get('teams')?.split(',') || [],
    availabilityFilter: (searchParams.get('availability') as FilterState['availabilityFilter']) || 'all',
    searchQuery: searchParams.get('search') || '',
    sortColumn: (searchParams.get('sort') as keyof FilterState) || 'fantasyPoints',
    sortDirection: (searchParams.get('dir') as 'asc' | 'desc') || 'desc',
    currentPage: parseInt(searchParams.get('page') || '1', 10),
    pageSize: parseInt(searchParams.get('size') || '50', 10),
  }));

  // Sync filters to URL query params
  useEffect(() => {
    const params = new URLSearchParams();

    if (filters.positionFilter.length > 0) {
      params.set('positions', filters.positionFilter.join(','));
    }
    if (filters.teamFilter.length > 0) {
      params.set('teams', filters.teamFilter.join(','));
    }
    if (filters.availabilityFilter !== 'all') {
      params.set('availability', filters.availabilityFilter);
    }
    if (filters.searchQuery) {
      params.set('search', filters.searchQuery);
    }
    if (filters.sortColumn !== 'fantasyPoints') {
      params.set('sort', filters.sortColumn);
    }
    if (filters.sortDirection !== 'desc') {
      params.set('dir', filters.sortDirection);
    }
    if (filters.currentPage !== 1) {
      params.set('page', filters.currentPage.toString());
    }
    if (filters.pageSize !== 50) {
      params.set('size', filters.pageSize.toString());
    }

    // Update URL without causing navigation
    const query = params.toString();
    const newUrl = query ? `?${query}` : window.location.pathname;
    router.replace(newUrl, { scroll: false });
  }, [filters, router]);

  // Update individual filter fields
  const updateFilters = (updates: Partial<FilterState>) => {
    setFilters((prev) => ({
      ...prev,
      ...updates,
      // Reset to page 1 when changing filters (except page change itself)
      ...(updates.currentPage === undefined ? { currentPage: 1 } : {}),
    }));
  };

  // Reset all filters
  const resetFilters = () => {
    setFilters({
      positionFilter: [],
      teamFilter: [],
      availabilityFilter: 'all',
      searchQuery: '',
      sortColumn: 'fantasyPoints',
      sortDirection: 'desc',
      currentPage: 1,
      pageSize: 50,
    });
  };

  return {
    filters,
    updateFilters,
    resetFilters,
  };
}
