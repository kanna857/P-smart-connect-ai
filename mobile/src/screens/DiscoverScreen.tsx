import React, { useState } from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { type Href, useRouter } from 'expo-router';

import {
  Button,
  Card,
  EmptyStateView,
  ErrorView,
  LoadingView,
  ScreenContainer,
  StatusBadge,
  TextField,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import {
  useIncomingRequests,
  useMyConnections,
  useOutgoingRequests,
} from '@/src/hooks/useConnections';
import { useDiscoverProfessionals } from '@/src/hooks/useProfiles';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';
import type { DiscoverableProfileCard } from '@/src/types/api';

const PAGE_SIZE = 15;

export function DiscoverScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);

  const [queryInput, setQueryInput] = useState('');
  const [skillInput, setSkillInput] = useState('');
  const [industryInput, setIndustryInput] = useState('');
  const [locationInput, setLocationInput] = useState('');
  const [showFilters, setShowFilters] = useState(false);

  const [appliedFilters, setAppliedFilters] = useState({
    q: '',
    skill: '',
    industry: '',
    location: '',
  });
  const [offset, setOffset] = useState(0);

  const { data: myConnSummary } = useMyConnections({ limit: 1, offset: 0 });
  const { data: incomingSummary } = useIncomingRequests({ limit: 1, offset: 0 });
  const { data: outgoingSummary } = useOutgoingRequests({ limit: 1, offset: 0 });

  const { data, isLoading, isError, error, refetch, isFetching } =
    useDiscoverProfessionals({
      q: appliedFilters.q || undefined,
      skill: appliedFilters.skill || undefined,
      industry: appliedFilters.industry || undefined,
      location: appliedFilters.location || undefined,
      limit: PAGE_SIZE,
      offset,
    });

  const handleSearch = () => {
    setOffset(0);
    setAppliedFilters({
      q: queryInput.trim(),
      skill: skillInput.trim(),
      industry: industryInput.trim(),
      location: locationInput.trim(),
    });
  };

  const handleClearFilters = () => {
    setQueryInput('');
    setSkillInput('');
    setIndustryInput('');
    setLocationInput('');
    setOffset(0);
    setAppliedFilters({ q: '', skill: '', industry: '', location: '' });
  };

  const activeFilterCount = [
    appliedFilters.skill,
    appliedFilters.industry,
    appliedFilters.location,
  ].filter(Boolean).length;

  const renderProfileCard = (item: DiscoverableProfileCard) => (
    <Pressable
      key={item.profile_id}
      onPress={() => router.push(ROUTES.DISCOVER_PROFILE(item.profile_id) as unknown as Href)}
      accessibilityRole="button"
      accessibilityLabel={`View ${item.display_name} professional profile`}
    >
      <Card style={styles.profileCard}>
        <View style={styles.cardHeader}>
          {item.avatar_url ? (
            <Image source={{ uri: item.avatar_url }} style={styles.avatarImage} />
          ) : (
            <View
              style={[
                styles.avatarFallback,
                { borderColor: item.accent_color || COLORS.blue600 },
              ]}
            >
              <Text style={styles.avatarInitial}>
                {item.display_name.trim().charAt(0).toUpperCase() || '?'}
              </Text>
            </View>
          )}

          <View style={styles.headerMeta}>
            <Text style={styles.profileName} numberOfLines={1}>
              {item.display_name}
            </Text>
            {item.headline ? (
              <Text style={styles.profileHeadline} numberOfLines={2}>
                {item.headline}
              </Text>
            ) : item.job_title || item.company_name ? (
              <Text style={styles.profileHeadline} numberOfLines={2}>
                {[item.job_title, item.company_name].filter(Boolean).join(' • ')}
              </Text>
            ) : null}
          </View>

          <Ionicons name="chevron-forward" size={18} color={COLORS.textMuted} />
        </View>

        <View style={styles.metaBadges}>
          {item.industry ? (
            <StatusBadge label={item.industry} tone="blue" />
          ) : null}
          {item.office_location ? (
            <StatusBadge label={item.office_location} tone="navy" />
          ) : null}
        </View>

        {item.skills && item.skills.length > 0 ? (
          <View style={styles.skillsWrap}>
            {item.skills.slice(0, 5).map((skill) => (
              <View key={skill} style={styles.skillChip}>
                <Text style={styles.skillChipText}>{skill}</Text>
              </View>
            ))}
          </View>
        ) : null}

        {item.bio ? (
          <Text style={styles.profileBio} numberOfLines={2}>
            {item.bio}
          </Text>
        ) : null}
      </Card>
    </Pressable>
  );

  return (
    <ScreenContainer>
      <View style={styles.topRow}>
        <View style={styles.titleBlock}>
          <Text style={styles.title}>Discover</Text>
          <Text style={styles.subtitle}>
            Opt-in directory of verified SmartConnect professionals
          </Text>
        </View>
        <StatusBadge label="Phase 4.2" tone="blue" />
      </View>

      {!session ? (
        <ErrorView
          title="Sign in to Discover"
          message="Professional discovery is available to registered SmartConnect members and strictly respects user privacy and block boundaries."
          onRetry={() => router.push(ROUTES.LOGIN)}
        />
      ) : (
        <>
          <View style={styles.networkNavRow}>
            <Button
              title={`Connections (${myConnSummary?.total_count ?? 0})`}
              variant="outline"
              onPress={() => router.push(ROUTES.MY_CONNECTIONS as unknown as Href)}
              style={styles.networkNavBtn}
            />
            <Button
              title={`Incoming (${incomingSummary?.total_count ?? 0})`}
              variant="outline"
              onPress={() => router.push(ROUTES.INCOMING_REQUESTS as unknown as Href)}
              style={styles.networkNavBtn}
            />
            <Button
              title={`Sent (${outgoingSummary?.total_count ?? 0})`}
              variant="outline"
              onPress={() => router.push(ROUTES.OUTGOING_REQUESTS as unknown as Href)}
              style={styles.networkNavBtn}
            />
          </View>

          <Card style={styles.searchCard}>
            <TextField
              label="Search Professionals"
              value={queryInput}
              onChangeText={setQueryInput}
              placeholder="Name, company, role, skill, or industry"
              onSubmitEditing={handleSearch}
              returnKeyType="search"
            />

            <View style={styles.filterToggleRow}>
              <Button
                title={
                  showFilters
                    ? 'Hide Filters'
                    : activeFilterCount > 0
                      ? `Filters (${activeFilterCount})`
                      : 'Add Filters'
                }
                variant="outline"
                onPress={() => setShowFilters((v) => !v)}
                style={styles.flexBtn}
                icon={
                  <Ionicons
                    name="options-outline"
                    size={16}
                    color={COLORS.navy900}
                  />
                }
              />
              <Button
                title="Search"
                onPress={handleSearch}
                loading={isFetching}
                style={styles.flexBtn}
                icon={
                  <Ionicons
                    name="search-outline"
                    size={16}
                    color={COLORS.textInverse}
                  />
                }
              />
            </View>

            {showFilters ? (
              <View style={styles.filtersBox}>
                <TextField
                  label="Skill"
                  value={skillInput}
                  onChangeText={setSkillInput}
                  placeholder="e.g. FastAPI, React Native, FinTech"
                />
                <TextField
                  label="Industry"
                  value={industryInput}
                  onChangeText={setIndustryInput}
                  placeholder="e.g. Software, Healthcare"
                />
                <TextField
                  label="Location (optional)"
                  value={locationInput}
                  onChangeText={setLocationInput}
                  placeholder="e.g. Bengaluru, Austin"
                />
                <Button
                  title="Reset All Search Filters"
                  variant="ghost"
                  onPress={handleClearFilters}
                />
              </View>
            ) : null}
          </Card>

          <Card style={styles.optInBanner}>
            <View style={styles.optInTextWrap}>
              <Text style={styles.optInTitle}>Want to appear in Discover?</Text>
              <Text style={styles.optInSub}>
                Enable Public Visibility & Discoverability on a business card profile.
              </Text>
            </View>
            <Button
              title="Configure"
              variant="outline"
              onPress={() => router.push(ROUTES.BUSINESS_PROFILES)}
            />
          </Card>

          {isLoading ? (
            <LoadingView message="Searching discoverable professionals..." />
          ) : isError ? (
            <ErrorView
              title="Discovery Unavailable"
              message={
                error instanceof Error
                  ? error.message
                  : 'Unable to load discoverable professionals right now.'
              }
              onRetry={() => refetch()}
            />
          ) : !data || data.items.length === 0 ? (
            <EmptyStateView
              icon="compass-outline"
              title="No matching professionals"
              description="No opt-in public profiles match your search criteria yet, or Migration 009 has not been applied."
            />
          ) : (
            <View style={styles.resultsList}>
              <Text style={styles.resultsCount}>
                Showing {offset + 1}–{offset + data.items.length} of {data.total_count}{' '}
                discoverable profile{data.total_count === 1 ? '' : 's'}
              </Text>
              {data.items.map(renderProfileCard)}

              <View style={styles.paginationRow}>
                <Button
                  title="Previous"
                  variant="outline"
                  onPress={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                  disabled={offset === 0 || isFetching}
                  style={styles.flexBtn}
                />
                <Button
                  title="Next Page"
                  variant="outline"
                  onPress={() => setOffset(offset + PAGE_SIZE)}
                  disabled={!data.has_more || isFetching}
                  style={styles.flexBtn}
                />
              </View>
            </View>
          )}
        </>
      )}
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  topRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    gap: SPACING.md,
  },
  titleBlock: {
    flex: 1,
    gap: 2,
  },
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  searchCard: {
    gap: SPACING.md,
  },
  filterToggleRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
  },
  networkNavRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
  },
  networkNavBtn: {
    minHeight: 40,
    paddingHorizontal: SPACING.md,
    paddingVertical: SPACING.xs,
  },
  flexBtn: {
    flex: 1,
  },
  filtersBox: {
    gap: SPACING.sm,
    paddingTop: SPACING.xs,
    borderTopWidth: 1,
    borderTopColor: COLORS.border,
  },
  optInBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.md,
    backgroundColor: COLORS.blueSoft,
    borderColor: COLORS.blueBorder,
  },
  optInTextWrap: {
    flex: 1,
    gap: 2,
  },
  optInTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  optInSub: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  resultsList: {
    gap: SPACING.md,
  },
  resultsCount: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textMuted,
    fontWeight: '600',
  },
  profileCard: {
    gap: SPACING.sm,
  },
  cardHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  avatarImage: {
    width: 48,
    height: 48,
    borderRadius: RADII.pill,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  avatarFallback: {
    width: 48,
    height: 48,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.blueSoft,
    borderWidth: 1.5,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarInitial: {
    fontSize: 18,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  headerMeta: {
    flex: 1,
    gap: 2,
  },
  profileName: {
    fontSize: 16,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  profileHeadline: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  metaBadges: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
  },
  skillsWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  skillChip: {
    backgroundColor: COLORS.surfaceAlt,
    borderRadius: RADII.pill,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  skillChipText: {
    fontSize: 11,
    fontWeight: '600',
    color: COLORS.navy800,
  },
  profileBio: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
    lineHeight: 18,
  },
  paginationRow: {
    flexDirection: 'row',
    gap: SPACING.sm,
    marginTop: SPACING.xs,
  },
});
