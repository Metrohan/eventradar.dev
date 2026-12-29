import React from 'react'
import { useQuery } from 'react-query'
import { useSearchParams } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { publicAPI } from '../services/api'
import EventCard from './EventCard'
import LoadingSpinner from './LoadingSpinner'
import ErrorMessage from './ErrorMessage'
import TagBadge, { TAG_STYLES } from './TagBadge'
import { readSavedFilters, saveFilters, useFavorites } from '../hooks/useBrowserPreferences'
import { isPastEvent } from '../utils/eventDates'

/**
 * Etkinlik filtreleme + listeleme mantığı. HomePage ve kategori/zaman bazlı
 * SEO landing sayfaları (frontend/src/pages/landing/) bu bileşeni paylaşır;
 * her sayfa sadece hangi filtrenin önceden seçili geleceğini ve (varsa) ek bir
 * tarih bazlı süzgeci (extraFilter) belirler.
 */
const EventListing = ({
  title,
  intro = null,
  initialTags = [],
  initialLocation = '',
  extraFilter = null,
  emptyStateText,
  searchTerm: controlledSearchTerm,
  onSearchTermChange,
}) => {
  const { t } = useTranslation()
  // title/emptyStateText can't default via destructuring (`= '...'`) if the
  // default needs t() — hooks can't run before the component body starts.
  // HomePage passes neither prop, so these translated defaults are what it
  // shows; landing pages override both with their own translated values.
  const effectiveTitle = title ?? t('eventListing.defaultTitle')
  const effectiveEmptyStateText = emptyStateText ?? t('eventListing.defaultEmptyStateText')
  const [searchParams, setSearchParams] = useSearchParams()
  const usesPresetFilters = initialTags.length > 0 || Boolean(initialLocation) || Boolean(extraFilter)
  const savedFilters = React.useMemo(
    () => usesPresetFilters ? {} : readSavedFilters(),
    [usesPresetFilters]
  )
  const { favorites } = useFavorites()

  const [internalSearchTerm, setInternalSearchTerm] = React.useState(() => searchParams.get('q') || '')
  const searchTerm = controlledSearchTerm !== undefined ? controlledSearchTerm : internalSearchTerm
  const setSearchTerm = onSearchTermChange || setInternalSearchTerm
  const [selectedSource, setSelectedSource] = React.useState(() => searchParams.get('source') || savedFilters.source || '')
  const [sourceMode, setSourceMode] = React.useState(() => searchParams.get('sourceMode') === 'exclude' ? 'exclude' : (savedFilters.sourceMode || 'include'))
  const [selectedLocation, setSelectedLocation] = React.useState(() => searchParams.get('location') || initialLocation || savedFilters.location || '')
  const [locationMode, setLocationMode] = React.useState(() => searchParams.get('locationMode') === 'exclude' ? 'exclude' : (savedFilters.locationMode || 'include'))
  const [showPastEvents, setShowPastEvents] = React.useState(() => searchParams.get('past') === '1')
  const [selectedTags, setSelectedTags] = React.useState(() => {
    const fromUrl = searchParams.get('tags')
    return fromUrl ? fromUrl.split(',') : (initialTags.length ? initialTags : savedFilters.tags || [])
  })
  const [excludedTags, setExcludedTags] = React.useState(() => {
    const fromUrl = searchParams.get('excludeTags')
    return fromUrl ? fromUrl.split(',') : (savedFilters.excludedTags || [])
  })
  const [freeOnly, setFreeOnly] = React.useState(() => searchParams.has('free') ? searchParams.get('free') === '1' : Boolean(savedFilters.freeOnly))
  const [favoritesOnly, setFavoritesOnly] = React.useState(() => searchParams.get('favorites') === '1')
  // Nothing is hidden for being off-topic; a visitor can narrow the list to tech-related events.
  const [techOnly, setTechOnly] = React.useState(() => searchParams.get('tech') === '1')
  // Events one can attend physically: in person or hybrid (online-only and unknown attendance are left out).
  const [inPersonOnly, setInPersonOnly] = React.useState(() => searchParams.get('inperson') === '1')
  // Exclusion ("NOT") filters, issue #131. They drop events that match the chosen
  // value and keep everything else, including events where the field is unknown.
  const [excludedCity, setExcludedCity] = React.useState(() => searchParams.get('exclude_city') || '')
  const [excludedAttendance, setExcludedAttendance] = React.useState(() => searchParams.get('exclude_attendance') || '')
  const [dateFrom, setDateFrom] = React.useState(() => searchParams.get('from') || '')
  const [dateTo, setDateTo] = React.useState(() => searchParams.get('to') || '')

  // Filtreleri URL parametrelerine yansıtır, böylece filtrelenmiş görünüm
  // paylaşılabilir bir link olur (bkz. issue #25 kabul kriteri).
  React.useEffect(() => {
    const params = {}
    if (searchTerm) params.q = searchTerm
    if (selectedSource) {
      params.source = selectedSource
      if (sourceMode === 'exclude') params.sourceMode = 'exclude'
    }
    if (selectedLocation) {
      params.location = selectedLocation
      if (locationMode === 'exclude') params.locationMode = 'exclude'
    }
    if (showPastEvents) params.past = '1'
    if (selectedTags.length > 0) params.tags = selectedTags.join(',')
    if (excludedTags.length > 0) params.excludeTags = excludedTags.join(',')
    if (freeOnly) params.free = '1'
    if (favoritesOnly) params.favorites = '1'
    if (techOnly) params.tech = '1'
    if (inPersonOnly) params.inperson = '1'
    if (excludedCity) params.exclude_city = excludedCity
    if (excludedAttendance) params.exclude_attendance = excludedAttendance
    if (dateFrom) params.from = dateFrom
    if (dateTo) params.to = dateTo
    setSearchParams(params, { replace: true })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchTerm, selectedSource, sourceMode, selectedLocation, locationMode, showPastEvents, selectedTags, excludedTags, freeOnly, favoritesOnly, techOnly, inPersonOnly, excludedCity, excludedAttendance, dateFrom, dateTo])

  React.useEffect(() => {
    if (usesPresetFilters) return
    saveFilters({ source: selectedSource, sourceMode, location: selectedLocation, locationMode, tags: selectedTags, excludedTags, freeOnly })
  }, [usesPresetFilters, selectedSource, sourceMode, selectedLocation, locationMode, selectedTags, excludedTags, freeOnly])

  const { data: eventsData, isLoading, error } = useQuery(
    showPastEvents ? 'events-history' : 'events',
    () => publicAPI.getAllEvents(!showPastEvents)
  )

  const filterOptions = React.useMemo(() => {
    if (!eventsData?.data?.events) return { locations: [], sources: [], cities: [] }
    const events = eventsData.data.events
    const locations = [...new Set(events.map(e => e.location).filter(Boolean))].sort()
    const sources = [...new Set(events.map(e => e.source).filter(Boolean))].sort()
    const cities = [...new Set(events.map(e => e.city).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'tr'))
    return { locations, sources, cities }
  }, [eventsData])

  if (isLoading) return <LoadingSpinner />
  if (error) return <ErrorMessage message={t('eventListing.loadError')} />

  const allEvents = eventsData?.data?.events || []

  const filteredEvents = allEvents.filter(event => {
    if (!showPastEvents && isPastEvent(event)) return false
    if (searchTerm) {
      const s = searchTerm.toLowerCase()
      if (!event.title?.toLowerCase().includes(s) && !event.description?.toLowerCase().includes(s)) return false
    }
    if (selectedSource) {
      if (sourceMode === 'exclude' ? event.source === selectedSource : event.source !== selectedSource) return false
    }
    if (selectedLocation) {
      if (locationMode === 'exclude' ? event.location === selectedLocation : event.location !== selectedLocation) return false
    }
    if (selectedTags.length > 0 || excludedTags.length > 0) {
      const eventTags = event.tags || []
      if (selectedTags.length > 0 && !selectedTags.some(t => eventTags.includes(t))) return false
      if (excludedTags.length > 0 && excludedTags.some(t => eventTags.includes(t))) return false
    }
    if (freeOnly) {
      // Events have no structured price field; this is a best-effort keyword
      // match on title/description, not a reliable "is free" signal. Many
      // genuinely free events won't mention price at all and still won't match.
      const text = `${event.title || ''} ${event.description || ''}`.toLocaleLowerCase('tr-TR')
      const freeKeywords = ['ücretsiz', 'bedava', 'ücret yok', 'ücret alınmamaktadır', 'katılım ücretsiz']
      if (!freeKeywords.some(k => text.includes(k))) return false
    }
    if (favoritesOnly && !favorites.includes(String(event.id))) return false
    if (techOnly && event.topic === 'general') return false
    if (inPersonOnly && event.attendance !== 'in_person' && event.attendance !== 'hybrid') return false
    if (excludedCity && event.city === excludedCity) return false
    if (excludedAttendance && event.attendance === excludedAttendance) return false
    if (dateFrom) {
      if (!event.date || new Date(event.date) < new Date(dateFrom)) return false
    }
    if (dateTo) {
      // dateTo günün tamamını kapsasın diye gün sonuna kadar dahil ediyoruz
      const endOfDay = new Date(dateTo)
      endOfDay.setHours(23, 59, 59, 999)
      if (!event.date || new Date(event.date) > endOfDay) return false
    }
    if (extraFilter && !extraFilter(event)) return false
    return true
  }).sort((a, b) => {
    // Hand-added events (source "Admin") that haven't passed yet come first.
    const pinnedA = a.source === 'Admin' && !isPastEvent(a)
    const pinnedB = b.source === 'Admin' && !isPastEvent(b)
    if (pinnedA !== pinnedB) return pinnedA ? -1 : 1
    if (!a.date) return 1
    if (!b.date) return -1
    return new Date(a.date) - new Date(b.date)
  })

  const clearFilters = () => {
    setSearchTerm('')
    setSelectedSource('')
    setSourceMode('include')
    setSelectedLocation('')
    setLocationMode('include')
    setShowPastEvents(false)
    setSelectedTags([])
    setExcludedTags([])
    setFreeOnly(false)
    setFavoritesOnly(false)
    setTechOnly(false)
    setInPersonOnly(false)
    setExcludedCity('')
    setExcludedAttendance('')
    setDateFrom('')
    setDateTo('')
  }

  const toggleTag = (name) => {
    if (selectedTags.includes(name)) {
      setSelectedTags(prev => prev.filter(t => t !== name))
      setExcludedTags(prev => [...prev, name])
    } else if (excludedTags.includes(name)) {
      setExcludedTags(prev => prev.filter(t => t !== name))
    } else {
      setSelectedTags(prev => [...prev, name])
    }
  }

  const hasNegativeFilters = (selectedSource && sourceMode === 'exclude') ||
    (selectedLocation && locationMode === 'exclude') ||
    excludedTags.length > 0

  const hasFilters = searchTerm || selectedSource || selectedLocation || showPastEvents ||
    selectedTags.length > 0 || excludedTags.length > 0 || freeOnly || favoritesOnly || techOnly || inPersonOnly || excludedCity || excludedAttendance || dateFrom || dateTo

  return (
    <div className="container py-4">
      {intro && <div className="mb-4">{intro}</div>}

      {/* Filters */}
      <div className="filters-section mb-4">
        <div className="filter-row">
          <div className="filter-select-wrap" style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
            <select
              className="filter-select"
              value={selectedSource}
              onChange={e => {
                setSelectedSource(e.target.value)
                if (!e.target.value) setSourceMode('include')
              }}
              aria-label={t('eventListing.selectPlatform')}
            >
              <option value="">{t('eventListing.allPlatforms')}</option>
              {filterOptions.sources.map(src => (
                <option key={src} value={src}>{src}</option>
              ))}
            </select>
            <i className="fas fa-chevron-down filter-select-arrow"></i>
            {selectedSource && (
              <button
                type="button"
                className="filter-toggle"
                onClick={() => setSourceMode(prev => prev === 'include' ? 'exclude' : 'include')}
                title={t('eventListing.toggleFilterMode')}
                aria-label={t('eventListing.toggleFilterMode')}
                style={sourceMode === 'exclude' ? { color: '#ef4444', borderColor: 'rgba(239,68,68,0.5)', background: 'rgba(239,68,68,0.15)', fontWeight: 700 } : { fontWeight: 700 }}
              >
                {sourceMode === 'exclude' ? t('eventListing.excludeMode') : t('eventListing.includeMode')}
              </button>
            )}
          </div>

          {filterOptions.locations.length > 0 && (
            <div className="filter-select-wrap" style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
              <select
                className="filter-select"
                value={selectedLocation}
                onChange={e => {
                  setSelectedLocation(e.target.value)
                  if (!e.target.value) setLocationMode('include')
                }}
                aria-label={t('eventListing.selectLocation')}
              >
                <option value="">{t('eventListing.allLocations')}</option>
                {filterOptions.locations.map(loc => (
                  <option key={loc} value={loc}>{loc}</option>
                ))}
              </select>
              <i className="fas fa-chevron-down filter-select-arrow"></i>
              {selectedLocation && (
                <button
                  type="button"
                  className="filter-toggle"
                  onClick={() => setLocationMode(prev => prev === 'include' ? 'exclude' : 'include')}
                  title={t('eventListing.toggleFilterMode')}
                  aria-label={t('eventListing.toggleFilterMode')}
                  style={locationMode === 'exclude' ? { color: '#ef4444', borderColor: 'rgba(239,68,68,0.5)', background: 'rgba(239,68,68,0.15)', fontWeight: 700 } : { fontWeight: 700 }}
                >
                  {locationMode === 'exclude' ? t('eventListing.excludeMode') : t('eventListing.includeMode')}
                </button>
              )}
            </div>
          )}

          <label className={`filter-toggle ${showPastEvents ? 'active' : ''}`}>
            <input
              type="checkbox"
              checked={showPastEvents}
              onChange={e => setShowPastEvents(e.target.checked)}
            />
            <i className="fas fa-history"></i>
            {t('eventListing.showPast')}
          </label>

          <label className={`filter-toggle ${freeOnly ? 'active' : ''}`}>
            <input
              type="checkbox"
              checked={freeOnly}
              onChange={e => setFreeOnly(e.target.checked)}
            />
            <i className="fas fa-tag"></i>
            {t('eventListing.freeOnly')}
          </label>

          <label className={`filter-toggle ${favoritesOnly ? 'active' : ''}`}>
            <input
              type="checkbox"
              checked={favoritesOnly}
              onChange={e => setFavoritesOnly(e.target.checked)}
            />
            <i className="fas fa-bookmark"></i>
            {t('eventListing.favoritesOnly')}
          </label>

          <label className={`filter-toggle ${techOnly ? 'active' : ''}`}>
            <input
              type="checkbox"
              checked={techOnly}
              onChange={e => setTechOnly(e.target.checked)}
            />
            <i className="fas fa-microchip"></i>
            {t('eventListing.techOnly')}
          </label>

          <label className={`filter-toggle ${inPersonOnly ? 'active' : ''}`}>
            <input
              type="checkbox"
              checked={inPersonOnly}
              onChange={e => setInPersonOnly(e.target.checked)}
            />
            <i className="fas fa-location-dot"></i>
            {t('eventListing.inPersonOnly')}
          </label>

          {filterOptions.cities.length > 0 && (
            <div className="filter-select-wrap">
              <select
                className="filter-select"
                value={excludedCity}
                onChange={e => setExcludedCity(e.target.value)}
                aria-label={t('eventListing.excludeCity')}
              >
                <option value="">{t('eventListing.excludeCity')}</option>
                {filterOptions.cities.map(city => (
                  <option key={city} value={city}>{city}</option>
                ))}
              </select>
              <i className="fas fa-chevron-down filter-select-arrow"></i>
            </div>
          )}

          <div className="filter-select-wrap">
            <select
              className="filter-select"
              value={excludedAttendance}
              onChange={e => setExcludedAttendance(e.target.value)}
              aria-label={t('eventListing.excludeAttendance')}
            >
              <option value="">{t('eventListing.excludeAttendance')}</option>
              <option value="online">{t('eventListing.attendanceOnline')}</option>
              <option value="in_person">{t('eventListing.attendanceInPerson')}</option>
              <option value="hybrid">{t('eventListing.attendanceHybrid')}</option>
            </select>
            <i className="fas fa-chevron-down filter-select-arrow"></i>
          </div>
          <div className="filter-date-range" style={{ marginLeft: 'auto' }}>
            <input
              type="date"
              className="filter-select filter-date-input"
              value={dateFrom}
              onChange={e => setDateFrom(e.target.value)}
              aria-label={t('eventListing.dateFrom')}
            />
            <span style={{ color: 'var(--text-muted)' }}>–</span>
            <input
              type="date"
              className="filter-select filter-date-input"
              value={dateTo}
              onChange={e => setDateTo(e.target.value)}
              aria-label={t('eventListing.dateTo')}
            />
          </div>

          {hasFilters && (
            <button
              className="filter-toggle"
              onClick={clearFilters}
              style={{ color: 'var(--danger)', borderColor: 'rgba(239,68,68,0.3)' }}
            >
              <i className="fas fa-times"></i>
              {t('eventListing.clear')}
            </button>
          )}
        </div>

        <div className="filter-row" style={{ marginTop: '10px', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
          <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)', fontWeight: 600, letterSpacing: '0.05em', flexShrink: 0 }}>
            {t('eventListing.categoryLabel')}
          </span>
          {Object.keys(TAG_STYLES).map(name => (
            <TagBadge
              key={name}
              name={name}
              filterState={selectedTags.includes(name) ? 'include' : excludedTags.includes(name) ? 'exclude' : 'neutral'}
              clickable
              onClick={() => toggleTag(name)}
            />
          ))}
        </div>

        {hasNegativeFilters && (
          <div className="filter-row" style={{ marginTop: '8px', gap: '6px', flexWrap: 'wrap', alignItems: 'center' }}>
            {selectedSource && sourceMode === 'exclude' && (
              <button
                type="button"
                className="filter-toggle"
                onClick={() => { setSelectedSource(''); setSourceMode('include') }}
                style={{ color: '#ef4444', borderColor: 'rgba(239,68,68,0.5)', background: 'rgba(239,68,68,0.15)', fontSize: '0.75rem', padding: '2px 8px' }}
              >
                <span>{t('eventListing.notPrefix')}</span>
                <span style={{ textDecoration: 'line-through' }}>{selectedSource}</span>
                <i className="fas fa-times" style={{ marginLeft: '4px' }}></i>
              </button>
            )}
            {selectedLocation && locationMode === 'exclude' && (
              <button
                type="button"
                className="filter-toggle"
                onClick={() => { setSelectedLocation(''); setLocationMode('include') }}
                style={{ color: '#ef4444', borderColor: 'rgba(239,68,68,0.5)', background: 'rgba(239,68,68,0.15)', fontSize: '0.75rem', padding: '2px 8px' }}
              >
                <span>{t('eventListing.notPrefix')}</span>
                <span style={{ textDecoration: 'line-through' }}>{selectedLocation}</span>
                <i className="fas fa-times" style={{ marginLeft: '4px' }}></i>
              </button>
            )}
            {excludedTags.map(tag => (
              <button
                key={`neg-${tag}`}
                type="button"
                className="filter-toggle"
                onClick={() => setExcludedTags(prev => prev.filter(t => t !== tag))}
                style={{ color: '#ef4444', borderColor: 'rgba(239,68,68,0.5)', background: 'rgba(239,68,68,0.15)', fontSize: '0.75rem', padding: '2px 8px' }}
              >
                <span>{t('eventListing.notPrefix')}</span>
                <span style={{ textDecoration: 'line-through' }}>{t(TAG_STYLES[tag]?.labelKey || tag)}</span>
                <i className="fas fa-times" style={{ marginLeft: '4px' }}></i>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Section header */}
      <div className="section-header">
        <div className="section-title">
          <span className="section-title-icon">
            <i className="fas fa-calendar-alt"></i>
          </span>
          {effectiveTitle}
        </div>
        <span className="results-count">
          {t('eventListing.resultsCount', { count: filteredEvents.length })}
        </span>
      </div>

      {/* Events grid */}
      {filteredEvents.length === 0 ? (
        <div className="empty-state">
          <div className="empty-state-icon">
            <i className="fas fa-search"></i>
          </div>
          <h4>{t('eventListing.noEventsFound')}</h4>
          <p>{effectiveEmptyStateText}</p>
          {hasFilters && (
            <button className="btn-outline-primary" onClick={clearFilters}>
              <i className="fas fa-times me-1"></i>
              {t('eventListing.clearFilters')}
            </button>
          )}
        </div>
      ) : (
        <div className="row g-4">
          {filteredEvents.map(event => (
            <div key={event.id} className="col-lg-6 col-xl-4">
              <EventCard event={event} />
            </div>
          ))}
        </div>
      )}

      {/* Etkinlik ekleme CTA */}
      <div
        className="text-center cta-block"
        style={{
          background: 'var(--bg-card)',
          border: '1px solid var(--border-subtle)',
          borderRadius: '20px',
          marginTop: '3rem',
          padding: '3rem 2rem',
        }}
      >
        <div
          style={{
            width: 56, height: 56,
            borderRadius: '14px',
            background: 'rgba(56,189,248,0.1)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            margin: '0 auto 1rem',
            fontSize: '1.4rem',
            color: 'var(--action-primary)',
          }}
        >
          <i className="fas fa-plus"></i>
        </div>
        <h4 style={{ fontWeight: 700, marginBottom: '0.5rem' }}>
          {t('eventListing.ctaHeading')}
        </h4>
        <p className="text-muted" style={{ fontSize: '0.9rem', marginBottom: '1.25rem' }}>
          {t('eventListing.ctaText')}
        </p>
        <a href="/etkinlik-talep" className="btn-primary">
          {t('footer.quickLinks.addEvent')}
          <i className="fas fa-arrow-right" style={{ fontSize: '0.8rem' }}></i>
        </a>
      </div>
    </div>
  )
}

export default EventListing
