import React, { useMemo, useState } from 'react';
import {
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import {
  Button,
  Card,
  CategoryTagPicker,
  DuplicateResolutionModal,
  EmptyStateView,
  ErrorView,
  LoadingView,
  ScreenContainer,
  StatusBadge,
  TextField,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import {
  useCheckDuplicates,
  useContactFacets,
  useSaveContact,
  useSavedContacts,
} from '@/src/hooks/useContacts';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';
import {
  CONTACT_CATEGORIES,
  type ContactCategory,
  type ContactSortBy,
  type DuplicateAction,
  type DuplicateMatchItem,
  type SavedContactCreatePayload,
} from '@/src/types/api';

function parseMulti(raw: string): string[] {
  return raw
    .split(/[\n,;]+/)
    .map((v) => v.trim())
    .filter(Boolean);
}

const SORT_OPTIONS: Array<{ key: ContactSortBy; label: string }> = [
  { key: 'recent', label: 'Recently Added' },
  { key: 'alphabetical_asc', label: 'A → Z' },
  { key: 'alphabetical_desc', label: 'Z → A' },
  { key: 'updated', label: 'Last Updated' },
];

export function ContactsScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);

  const [searchQuery, setSearchQuery] = useState('');
  const [sortBy, setSortBy] = useState<ContactSortBy>('recent');
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState<ContactCategory | undefined>(
    undefined
  );
  const [selectedTags, setSelectedTags] = useState<string[]>([]);

  // Quick manual entry modal state
  const [showAddModal, setShowAddModal] = useState(false);
  const [manualName, setManualName] = useState('');
  const [manualTitle, setManualTitle] = useState('');
  const [manualCompany, setManualCompany] = useState('');
  const [manualPhone, setManualPhone] = useState('');
  const [manualEmail, setManualEmail] = useState('');
  const [manualCategory, setManualCategory] = useState<ContactCategory | null>(null);
  const [manualTags, setManualTags] = useState<string[]>([]);
  const [manualNotes, setManualNotes] = useState('');
  const [manualError, setManualError] = useState<string | null>(null);
  const [duplicateMatches, setDuplicateMatches] = useState<DuplicateMatchItem[]>([]);
  const [showDuplicateModal, setShowDuplicateModal] = useState(false);

  const { data: facets } = useContactFacets();
  const {
    data: contacts,
    isLoading,
    isError,
    error,
    refetch,
  } = useSavedContacts({
    search: searchQuery,
    tags: selectedTags,
    category: selectedCategory,
    favoritesOnly,
    sortBy,
  });

  const checkDupMutation = useCheckDuplicates();
  const saveMutation = useSaveContact();

  const availableTags = useMemo(() => {
    if (facets?.custom_tags && facets.custom_tags.length > 0) {
      return facets.custom_tags;
    }
    const map = new Map<string, number>();
    (contacts ?? []).forEach((c) => {
      c.tags.forEach((t) => map.set(t, (map.get(t) ?? 0) + 1));
    });
    return Array.from(map.entries())
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [facets, contacts]);

  const categoryCounts = useMemo(() => {
    const map: Record<string, number> = {};
    (facets?.predefined_categories ?? []).forEach((item) => {
      map[item.name] = item.count;
    });
    return map;
  }, [facets]);

  const toggleFilterTag = (tag: string) => {
    setSelectedTags((prev) =>
      prev.includes(tag) ? prev.filter((item) => item !== tag) : [...prev, tag]
    );
  };

  const resetManualModal = () => {
    setShowAddModal(false);
    setShowDuplicateModal(false);
    setManualName('');
    setManualTitle('');
    setManualCompany('');
    setManualPhone('');
    setManualEmail('');
    setManualCategory(null);
    setManualTags([]);
    setManualNotes('');
    setManualError(null);
  };

  const buildManualPayload = (
    duplicateAction: DuplicateAction,
    targetContactId?: string,
    mergeFields?: string[]
  ): SavedContactCreatePayload => ({
    full_name: manualName.trim(),
    job_title: manualTitle.trim() || null,
    company_name: manualCompany.trim() || null,
    category: manualCategory,
    phones: parseMulti(manualPhone),
    emails: parseMulti(manualEmail),
    tags: manualTags,
    notes: manualNotes.trim() || null,
    source: 'manual_entry',
    duplicate_action: duplicateAction,
    target_contact_id: targetContactId ?? null,
    merge_fields: mergeFields ?? [],
  });

  const finalizeManualSave = async (
    duplicateAction: DuplicateAction,
    targetContactId?: string,
    mergeFields?: string[]
  ) => {
    setManualError(null);
    try {
      const saved = await saveMutation.mutateAsync(
        buildManualPayload(duplicateAction, targetContactId, mergeFields)
      );
      resetManualModal();
      router.push(ROUTES.CONTACT_DETAIL(saved.id));
    } catch (err) {
      setManualError(err instanceof Error ? err.message : 'Unable to save contact.');
    }
  };

  const handleCreateManual = async () => {
    if (!manualName.trim()) {
      setManualError('Full name is required.');
      return;
    }
    setManualError(null);
    try {
      const dupRes = await checkDupMutation.mutateAsync({
        full_name: manualName.trim(),
        company_name: manualCompany.trim() || null,
        phones: parseMulti(manualPhone),
        emails: parseMulti(manualEmail),
      });
      if (dupRes.has_duplicates && dupRes.matches.length > 0) {
        setDuplicateMatches(dupRes.matches);
        setShowDuplicateModal(true);
        return;
      }
      await finalizeManualSave('create_new');
    } catch (err) {
      setManualError(err instanceof Error ? err.message : 'Unable to check duplicates.');
    }
  };

  const hasActiveFilters = Boolean(
    searchQuery || selectedCategory || selectedTags.length > 0 || favoritesOnly || sortBy !== 'recent'
  );

  return (
    <ScreenContainer>
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.title}>Contacts</Text>
          <Text style={styles.subtitle}>
            {facets
              ? `${facets.total_contacts} verified contact${facets.total_contacts === 1 ? '' : 's'} • RLS vault`
              : 'RLS-protected private contact vault'}
          </Text>
        </View>
        {session ? (
          <Button
            title="Add"
            onPress={() => setShowAddModal(true)}
            variant="outline"
            icon={<Ionicons name="person-add-outline" size={16} color={COLORS.navy900} />}
            style={styles.addBtn}
          />
        ) : (
          <StatusBadge label="Consent First" tone="success" />
        )}
      </View>

      <View style={styles.searchBar}>
        <Ionicons name="search-outline" size={18} color={COLORS.textMuted} />
        <TextInput
          value={searchQuery}
          onChangeText={setSearchQuery}
          placeholder="Search name, company, designation, phone, email"
          placeholderTextColor={COLORS.textMuted}
          style={styles.searchInput}
        />
        {searchQuery ? (
          <Pressable onPress={() => setSearchQuery('')} hitSlop={8}>
            <Ionicons name="close-circle" size={18} color={COLORS.textMuted} />
          </Pressable>
        ) : null}
      </View>

      {session ? (
        <>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={styles.filterRow}
          >
            <Pressable
              onPress={() => setSelectedCategory(undefined)}
              style={[
                styles.filterChip,
                !selectedCategory ? styles.filterChipActive : undefined,
              ]}
            >
              <Text
                style={[
                  styles.filterText,
                  !selectedCategory ? styles.filterTextActive : undefined,
                ]}
              >
                All Categories
              </Text>
            </Pressable>
            {CONTACT_CATEGORIES.map((cat) => {
              const active = selectedCategory === cat;
              const count = categoryCounts[cat];
              return (
                <Pressable
                  key={cat}
                  onPress={() => setSelectedCategory(active ? undefined : cat)}
                  style={[styles.filterChip, active ? styles.filterChipActive : undefined]}
                >
                  <Text style={[styles.filterText, active ? styles.filterTextActive : undefined]}>
                    {cat}
                    {typeof count === 'number' && count > 0 ? ` (${count})` : ''}
                  </Text>
                </Pressable>
              );
            })}
          </ScrollView>

          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={styles.filterRow}
          >
            {SORT_OPTIONS.map((opt) => {
              const active = sortBy === opt.key;
              return (
                <Pressable
                  key={opt.key}
                  onPress={() => setSortBy(opt.key)}
                  style={[styles.sortChip, active ? styles.sortChipActive : undefined]}
                >
                  <Text style={[styles.sortText, active ? styles.sortTextActive : undefined]}>
                    {opt.label}
                  </Text>
                </Pressable>
              );
            })}
            <Pressable
              onPress={() => setFavoritesOnly((prev) => !prev)}
              style={[styles.sortChip, favoritesOnly ? styles.sortChipActive : undefined]}
            >
              <Text style={[styles.sortText, favoritesOnly ? styles.sortTextActive : undefined]}>
                ★ Favorites
              </Text>
            </Pressable>
            {availableTags.map((item) => {
              const active = selectedTags.includes(item.name);
              return (
                <Pressable
                  key={item.name}
                  onPress={() => toggleFilterTag(item.name)}
                  style={[styles.sortChip, active ? styles.sortChipActive : undefined]}
                >
                  <Text style={[styles.sortText, active ? styles.sortTextActive : undefined]}>
                    #{item.name} ({item.count})
                  </Text>
                </Pressable>
              );
            })}
          </ScrollView>

          {hasActiveFilters ? (
            <Pressable
              onPress={() => {
                setSearchQuery('');
                setSelectedCategory(undefined);
                setSelectedTags([]);
                setFavoritesOnly(false);
                setSortBy('recent');
              }}
            >
              <Text style={styles.clearFiltersText}>Reset search &amp; filters</Text>
            </Pressable>
          ) : null}
        </>
      ) : null}

      {!session ? (
        <EmptyStateView
          icon="lock-closed-outline"
          title="Sign In to View Saved Contacts"
          description="Your verified business card contacts are private to your account via Supabase Row Level Security."
          actionLabel="Sign In"
          onAction={() => router.push(ROUTES.LOGIN)}
        />
      ) : isLoading ? (
        <LoadingView message="Loading verified contacts..." />
      ) : isError ? (
        <ErrorView
          message={error instanceof Error ? error.message : 'Unable to load contacts.'}
          onRetry={() => void refetch()}
        />
      ) : !contacts || contacts.length === 0 ? (
        <EmptyStateView
          icon="people-outline"
          title={hasActiveFilters ? 'No Matching Contacts' : 'Your Contact Vault is Empty'}
          description="SmartConnect AI never imports device contacts automatically. Scan a business card and confirm extracted fields to save contacts here."
          actionLabel="Open Card Scanner"
          onAction={() => router.push(ROUTES.TABS_SCANNER)}
        />
      ) : (
        <View style={styles.list}>
          {contacts.map((item) => (
            <Pressable
              key={item.id}
              onPress={() => router.push(ROUTES.CONTACT_DETAIL(item.id))}
            >
              <Card style={styles.contactCard}>
                <View style={styles.contactTop}>
                  <View style={styles.contactHeaderText}>
                    <Text style={styles.contactName}>{item.full_name}</Text>
                    {item.job_title || item.company_name ? (
                      <Text style={styles.contactSub}>
                        {[item.job_title, item.company_name].filter(Boolean).join(' • ')}
                      </Text>
                    ) : null}
                  </View>
                  <View style={styles.iconGroup}>
                    {item.category ? <StatusBadge label={item.category} tone="blue" /> : null}
                    {item.is_favorite ? (
                      <Ionicons name="star" size={16} color={COLORS.warning} />
                    ) : null}
                    {item.scanned_card_id ? (
                      <Ionicons name="card-outline" size={16} color={COLORS.blue600} />
                    ) : null}
                    {item.native_contact_id ? (
                      <Ionicons name="phone-portrait-outline" size={16} color={COLORS.success} />
                    ) : null}
                  </View>
                </View>

                {item.primary_phone || item.primary_email ? (
                  <View style={styles.metaBlock}>
                    {item.primary_phone ? (
                      <Text style={styles.metaText}>
                        {item.primary_phone}
                        {item.phones.length > 1 ? ` (+${item.phones.length - 1})` : ''}
                      </Text>
                    ) : null}
                    {item.primary_email ? (
                      <Text style={styles.metaText}>
                        {item.primary_email}
                        {item.emails.length > 1 ? ` (+${item.emails.length - 1})` : ''}
                      </Text>
                    ) : null}
                  </View>
                ) : null}

                {item.tags.length > 0 ? (
                  <View style={styles.tagRow}>
                    {item.tags.slice(0, 5).map((tag) => (
                      <View key={tag} style={styles.tagPill}>
                        <Text style={styles.tagText}>#{tag}</Text>
                      </View>
                    ))}
                  </View>
                ) : null}
              </Card>
            </Pressable>
          ))}
        </View>
      )}

      <Card style={styles.privacyNote}>
        <View style={styles.privacyHeader}>
          <Ionicons name="lock-closed-outline" size={18} color={COLORS.blue600} />
          <Text style={styles.privacyTitle}>Consent-First Privacy Guarantee</Text>
        </View>
        <Text style={styles.privacyBody}>
          Contacts and interaction history stay private inside your SmartConnect account via
          Supabase RLS. Native phonebook export runs only when explicitly confirmed.
        </Text>
      </Card>

      <Modal
        visible={showAddModal}
        animationType="slide"
        transparent
        onRequestClose={resetManualModal}
      >
        <View style={styles.modalBackdrop}>
          <View style={styles.modalSheet}>
            <View style={styles.headerRow}>
              <Text style={styles.modalTitle}>Add Contact Manually</Text>
              <Pressable onPress={resetManualModal} hitSlop={8}>
                <Ionicons name="close" size={22} color={COLORS.textSecondary} />
              </Pressable>
            </View>
            <ScrollView contentContainerStyle={styles.modalForm}>
              <TextField label="Full Name *" value={manualName} onChangeText={setManualName} />
              <TextField label="Designation" value={manualTitle} onChangeText={setManualTitle} />
              <TextField label="Company" value={manualCompany} onChangeText={setManualCompany} />
              <TextField
                label="Phone Numbers (comma or line separated)"
                value={manualPhone}
                onChangeText={setManualPhone}
                multiline
              />
              <TextField
                label="Emails (comma or line separated)"
                value={manualEmail}
                onChangeText={setManualEmail}
                autoCapitalize="none"
                multiline
              />
              <CategoryTagPicker
                category={manualCategory}
                onChangeCategory={setManualCategory}
                tags={manualTags}
                onChangeTags={setManualTags}
              />
              <TextField
                label="Personal Notes"
                value={manualNotes}
                onChangeText={setManualNotes}
                multiline
              />
              {manualError ? <Text style={styles.modalErr}>{manualError}</Text> : null}
              <Button
                title="Check Duplicates & Save"
                onPress={() => void handleCreateManual()}
                loading={checkDupMutation.isPending || saveMutation.isPending}
              />
            </ScrollView>
          </View>
        </View>
      </Modal>

      <DuplicateResolutionModal
        visible={showDuplicateModal}
        matches={duplicateMatches}
        onCancel={() => setShowDuplicateModal(false)}
        onSaveAsNew={() => void finalizeManualSave('create_new')}
        onUpdateExisting={(targetId) => void finalizeManualSave('update_existing', targetId)}
        onMergeExisting={(targetId, mergeFields) =>
          void finalizeManualSave('merge_existing', targetId, mergeFields)
        }
        isSubmitting={saveMutation.isPending}
      />
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  title: {
    ...TYPOGRAPHY.title,
    color: COLORS.navy900,
  },
  subtitle: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  addBtn: {
    minHeight: 38,
    paddingHorizontal: SPACING.md,
  },
  searchBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.md,
    paddingVertical: 10,
  },
  searchInput: {
    flex: 1,
    fontSize: 15,
    color: COLORS.textPrimary,
  },
  filterRow: {
    gap: SPACING.xs,
    paddingVertical: 2,
  },
  filterChip: {
    paddingHorizontal: SPACING.md,
    paddingVertical: 6,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  filterChipActive: {
    backgroundColor: COLORS.navy900,
    borderColor: COLORS.navy900,
  },
  filterText: {
    fontSize: 12.5,
    fontWeight: '600',
    color: COLORS.textSecondary,
  },
  filterTextActive: {
    color: COLORS.textInverse,
  },
  sortChip: {
    paddingHorizontal: SPACING.sm + 2,
    paddingVertical: 5,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.background,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  sortChipActive: {
    backgroundColor: COLORS.blue600,
    borderColor: COLORS.blue600,
  },
  sortText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.textSecondary,
  },
  sortTextActive: {
    color: COLORS.textInverse,
  },
  clearFiltersText: {
    fontSize: 12.5,
    fontWeight: '600',
    color: COLORS.blue600,
  },
  list: {
    gap: SPACING.sm,
  },
  contactCard: {
    gap: SPACING.xs,
  },
  contactTop: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    gap: SPACING.sm,
  },
  contactHeaderText: {
    flex: 1,
    gap: 2,
  },
  contactName: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  contactSub: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
  },
  iconGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  metaBlock: {
    gap: 2,
  },
  metaText: {
    fontSize: 13,
    color: COLORS.textSecondary,
  },
  tagRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
    marginTop: 2,
  },
  tagPill: {
    backgroundColor: COLORS.blueSoft,
    paddingHorizontal: SPACING.sm,
    paddingVertical: 2,
    borderRadius: RADII.pill,
  },
  tagText: {
    fontSize: 11.5,
    fontWeight: '600',
    color: COLORS.blue600,
  },
  privacyNote: {
    gap: SPACING.xs,
    backgroundColor: COLORS.blueSoft,
    borderColor: COLORS.blueBorder,
  },
  privacyHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.xs,
  },
  privacyTitle: {
    ...TYPOGRAPHY.subtitle,
    fontSize: 14,
    color: COLORS.navy900,
  },
  privacyBody: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textSecondary,
    lineHeight: 19,
  },
  modalBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(6, 14, 27, 0.65)',
    justifyContent: 'flex-end',
  },
  modalSheet: {
    backgroundColor: COLORS.background,
    borderTopLeftRadius: RADII.lg,
    borderTopRightRadius: RADII.lg,
    padding: SPACING.lg,
    maxHeight: '88%',
    gap: SPACING.sm,
  },
  modalTitle: {
    ...TYPOGRAPHY.subtitle,
    fontSize: 18,
    color: COLORS.navy900,
  },
  modalForm: {
    gap: SPACING.sm,
    paddingBottom: SPACING.md,
  },
  modalErr: {
    ...TYPOGRAPHY.caption,
    color: COLORS.error,
    fontWeight: '600',
  },
});
