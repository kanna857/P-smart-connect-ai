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
  EmptyStateView,
  ErrorView,
  LoadingView,
  ScreenContainer,
  StatusBadge,
  TextField,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { useSaveContact, useSavedContacts } from '@/src/hooks/useContacts';
import { ROUTES } from '@/src/navigation/routes';
import { useAuthStore } from '@/src/store/useAuthStore';

export function ContactsScreen() {
  const router = useRouter();
  const session = useAuthStore((s) => s.session);

  const [searchQuery, setSearchQuery] = useState('');
  const [recentOnly, setRecentOnly] = useState(false);
  const [selectedTag, setSelectedTag] = useState<string | undefined>(undefined);

  // Quick manual entry modal state
  const [showAddModal, setShowAddModal] = useState(false);
  const [manualName, setManualName] = useState('');
  const [manualTitle, setManualTitle] = useState('');
  const [manualCompany, setManualCompany] = useState('');
  const [manualPhone, setManualPhone] = useState('');
  const [manualEmail, setManualEmail] = useState('');
  const [manualTags, setManualTags] = useState('');
  const [manualError, setManualError] = useState<string | null>(null);

  const { data: contacts, isLoading, isError, error, refetch } = useSavedContacts({
    search: searchQuery,
    tag: selectedTag,
    recentOnly,
  });
  const saveMutation = useSaveContact();

  const availableTags = useMemo(() => {
    const tagSet = new Set<string>();
    (contacts ?? []).forEach((c) => {
      c.tags.forEach((t) => tagSet.add(t));
    });
    return Array.from(tagSet).sort();
  }, [contacts]);

  const handleCreateManual = async () => {
    if (!manualName.trim()) {
      setManualError('Full name is required.');
      return;
    }
    setManualError(null);
    try {
      const saved = await saveMutation.mutateAsync({
        full_name: manualName.trim(),
        job_title: manualTitle.trim() || null,
        company_name: manualCompany.trim() || null,
        phones: manualPhone.trim() ? [manualPhone.trim()] : [],
        emails: manualEmail.trim() ? [manualEmail.trim()] : [],
        tags: manualTags
          .split(',')
          .map((t) => t.trim())
          .filter(Boolean),
        source: 'manual_entry',
        duplicate_action: 'create_new',
      });
      setShowAddModal(false);
      setManualName('');
      setManualTitle('');
      setManualCompany('');
      setManualPhone('');
      setManualEmail('');
      setManualTags('');
      router.push(ROUTES.CONTACT_DETAIL(saved.id));
    } catch (err) {
      setManualError(err instanceof Error ? err.message : 'Unable to save contact.');
    }
  };

  return (
    <ScreenContainer>
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.title}>Contacts</Text>
          <Text style={styles.subtitle}>RLS-protected private contact vault</Text>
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
          placeholder="Search name, company, phone, or email"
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
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.filterRow}
        >
          <Pressable
            onPress={() => {
              setRecentOnly(false);
              setSelectedTag(undefined);
            }}
            style={[
              styles.filterChip,
              !recentOnly && !selectedTag ? styles.filterChipActive : undefined,
            ]}
          >
            <Text
              style={[
                styles.filterText,
                !recentOnly && !selectedTag ? styles.filterTextActive : undefined,
              ]}
            >
              All Contacts
            </Text>
          </Pressable>
          <Pressable
            onPress={() => setRecentOnly((prev) => !prev)}
            style={[styles.filterChip, recentOnly ? styles.filterChipActive : undefined]}
          >
            <Text style={[styles.filterText, recentOnly ? styles.filterTextActive : undefined]}>
              Recently Added
            </Text>
          </Pressable>
          {availableTags.map((tag) => {
            const active = selectedTag === tag;
            return (
              <Pressable
                key={tag}
                onPress={() => setSelectedTag(active ? undefined : tag)}
                style={[styles.filterChip, active ? styles.filterChipActive : undefined]}
              >
                <Text style={[styles.filterText, active ? styles.filterTextActive : undefined]}>
                  #{tag}
                </Text>
              </Pressable>
            );
          })}
        </ScrollView>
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
          title={
            searchQuery || selectedTag
              ? 'No Matching Contacts'
              : 'Your Contact Vault is Empty'
          }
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
                    {item.tags.slice(0, 4).map((tag) => (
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
          Contacts stay private inside your SmartConnect account (`saved_contacts.user_id = auth.uid()`).
          Native phonebook export only runs when explicitly confirmed by you.
        </Text>
      </Card>

      <Modal
        visible={showAddModal}
        animationType="slide"
        transparent
        onRequestClose={() => setShowAddModal(false)}
      >
        <View style={styles.modalBackdrop}>
          <View style={styles.modalSheet}>
            <View style={styles.headerRow}>
              <Text style={styles.modalTitle}>Add Contact Manually</Text>
              <Pressable onPress={() => setShowAddModal(false)} hitSlop={8}>
                <Ionicons name="close" size={22} color={COLORS.textSecondary} />
              </Pressable>
            </View>
            <ScrollView contentContainerStyle={styles.modalForm}>
              <TextField label="Full Name *" value={manualName} onChangeText={setManualName} />
              <TextField label="Designation" value={manualTitle} onChangeText={setManualTitle} />
              <TextField label="Company" value={manualCompany} onChangeText={setManualCompany} />
              <TextField label="Phone" value={manualPhone} onChangeText={setManualPhone} keyboardType="phone-pad" />
              <TextField label="Email" value={manualEmail} onChangeText={setManualEmail} autoCapitalize="none" keyboardType="email-address" />
              <TextField label="Tags (comma-separated)" value={manualTags} onChangeText={setManualTags} />
              {manualError ? <Text style={styles.modalErr}>{manualError}</Text> : null}
              <Button
                title="Save Contact"
                onPress={() => void handleCreateManual()}
                loading={saveMutation.isPending}
              />
            </ScrollView>
          </View>
        </View>
      </Modal>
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
    maxHeight: '85%',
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
