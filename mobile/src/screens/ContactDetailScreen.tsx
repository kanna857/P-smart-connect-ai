import React, { useEffect, useState } from 'react';
import {
  Alert,
  Image,
  Linking,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';

import {
  Button,
  Card,
  CategoryTagPicker,
  DuplicateResolutionModal,
  EnrichmentReviewModal,
  ErrorView,
  LoadingView,
  ScreenContainer,
  StatusBadge,
  TextField,
} from '@/src/components';
import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import {
  useCheckDuplicates,
  useContactInteractions,
  useCreateInteraction,
  useDeleteInteraction,
  useDeleteSavedContact,
  useEnrichContact,
  useSaveContact,
  useSavedContactDetail,
  useUpdateInteraction,
  useUpdateSavedContact,
} from '@/src/hooks/useContacts';
import { useSignedCardImageUrl } from '@/src/hooks/useScans';
import { contactService } from '@/src/services/contactService';
import {
  openDeviceContactSettings,
  saveToNativePhonebook,
} from '@/src/services/nativeContacts';
import type {
  CardSide,
  ContactCategory,
  ContactEnrichmentResult,
  ContactInteractionRecord,
  DuplicateMatchItem,
  EnrichmentSuggestionItem,
  InteractionType,
} from '@/src/types/api';
import { exportSavedContactVcf } from '@/src/utils/vcf';

interface ContactDetailScreenProps {
  contactId: string;
}

function parseList(raw: string): string[] {
  return raw
    .split(/[\n,;]+/)
    .map((v) => v.trim())
    .filter((v) => v.length > 0);
}

const INTERACTION_TYPES: Array<{ key: InteractionType; label: string }> = [
  { key: 'meeting', label: 'Meeting' },
  { key: 'call', label: 'Call' },
  { key: 'coffee', label: 'Coffee' },
  { key: 'conference', label: 'Conference' },
  { key: 'email', label: 'Email' },
  { key: 'follow_up', label: 'Follow-up' },
  { key: 'other', label: 'Other' },
];

export function ContactDetailScreen({ contactId }: ContactDetailScreenProps) {
  const router = useRouter();
  const { data: contact, isLoading, error, refetch } = useSavedContactDetail(contactId);
  const {
    data: interactions,
    isLoading: interactionsLoading,
  } = useContactInteractions(contactId);
  const updateMutation = useUpdateSavedContact();
  const deleteMutation = useDeleteSavedContact();
  const enrichMutation = useEnrichContact();
  const checkDupMutation = useCheckDuplicates();
  const saveContactMutation = useSaveContact();
  const createInteractionMutation = useCreateInteraction(contactId);
  const updateInteractionMutation = useUpdateInteraction(contactId);
  const deleteInteractionMutation = useDeleteInteraction(contactId);

  const { data: frontImage } = useSignedCardImageUrl(
    contact?.scanned_card_id ?? '',
    'front',
    Boolean(contact?.scanned_card_id && contact.has_front_image)
  );
  const { data: backImage } = useSignedCardImageUrl(
    contact?.scanned_card_id ?? '',
    'back',
    Boolean(contact?.scanned_card_id && contact.has_back_image)
  );

  const [activeSide, setActiveSide] = useState<CardSide>('front');
  const [editing, setEditing] = useState(false);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);
  const [errorNotice, setErrorNotice] = useState<string | null>(null);
  const [permissionBlocked, setPermissionBlocked] = useState(false);
  const [nativeBusy, setNativeBusy] = useState(false);
  const [vcfBusy, setVcfBusy] = useState(false);

  // VCF privacy filters for export
  const [shareEmail, setShareEmail] = useState(true);
  const [sharePhone, setSharePhone] = useState(true);
  const [shareCompany, setShareCompany] = useState(true);
  const [shareAddress, setShareAddress] = useState(true);
  const [shareNotes, setShareNotes] = useState(false);

  // Edit form fields
  const [fullName, setFullName] = useState('');
  const [jobTitle, setJobTitle] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [category, setCategory] = useState<ContactCategory | null>(null);
  const [phonesText, setPhonesText] = useState('');
  const [emailsText, setEmailsText] = useState('');
  const [websitesText, setWebsitesText] = useState('');
  const [address, setAddress] = useState('');
  const [linkedinUrl, setLinkedinUrl] = useState('');
  const [tags, setTags] = useState<string[]>([]);
  const [notes, setNotes] = useState('');

  // Phase 3.5 AI Enrichment, Duplicates & Interaction Modal state
  const [enrichResult, setEnrichResult] = useState<ContactEnrichmentResult | null>(null);
  const [showEnrichModal, setShowEnrichModal] = useState(false);
  const [duplicateMatches, setDuplicateMatches] = useState<DuplicateMatchItem[]>([]);
  const [showDuplicateModal, setShowDuplicateModal] = useState(false);

  const [showInteractionModal, setShowInteractionModal] = useState(false);
  const [editingInteractionId, setEditingInteractionId] = useState<string | null>(null);
  const [interactionType, setInteractionType] = useState<InteractionType>('meeting');
  const [interactionDateText, setInteractionDateText] = useState('');
  const [interactionLocation, setInteractionLocation] = useState('');
  const [interactionNotes, setInteractionNotes] = useState('');
  const [interactionError, setInteractionError] = useState<string | null>(null);

  useEffect(() => {
    if (!contact) return;
    setFullName(contact.full_name);
    setJobTitle(contact.job_title ?? '');
    setCompanyName(contact.company_name ?? '');
    setCategory(contact.category ?? null);
    setPhonesText(contact.phones.join('\n'));
    setEmailsText(contact.emails.join('\n'));
    setWebsitesText(contact.websites.join('\n'));
    setAddress(contact.address ?? '');
    setLinkedinUrl(contact.linkedin_url ?? '');
    setTags(contact.tags);
    setNotes(contact.notes ?? '');

    setShareEmail(contact.share_email_in_vcf);
    setSharePhone(contact.share_phone_in_vcf);
    setShareCompany(contact.share_company_in_vcf);
    setShareAddress(contact.share_address_in_vcf);
    setShareNotes(contact.share_notes_in_vcf);
  }, [contact]);

  const handleSaveEdits = async () => {
    if (!contact || !fullName.trim()) {
      setErrorNotice('Full name is required.');
      return;
    }
    setErrorNotice(null);
    setStatusNotice(null);
    try {
      await updateMutation.mutateAsync({
        contactId: contact.id,
        payload: {
          full_name: fullName.trim(),
          job_title: jobTitle.trim() || null,
          company_name: companyName.trim() || null,
          category,
          phones: parseList(phonesText),
          emails: parseList(emailsText),
          websites: parseList(websitesText),
          address: address.trim() || null,
          linkedin_url: linkedinUrl.trim() || null,
          tags,
          notes: notes.trim() || null,
        },
      });
      setEditing(false);
      setStatusNotice('Contact changes saved.');
    } catch (err) {
      setErrorNotice(err instanceof Error ? err.message : 'Unable to save contact edits.');
    }
  };

  const handleToggleFavorite = async () => {
    if (!contact) return;
    try {
      await updateMutation.mutateAsync({
        contactId: contact.id,
        payload: { is_favorite: !contact.is_favorite },
      });
    } catch (err) {
      setErrorNotice(err instanceof Error ? err.message : 'Unable to update favorite status.');
    }
  };

  const executeNativeSave = async () => {
    if (!contact) return;
    setNativeBusy(true);
    setErrorNotice(null);
    setStatusNotice(null);
    setPermissionBlocked(false);
    try {
      const result = await saveToNativePhonebook({
        fullName: contact.full_name,
        firstName: contact.first_name,
        lastName: contact.last_name,
        jobTitle: contact.job_title,
        companyName: contact.company_name,
        emails: contact.emails,
        phones: contact.phones,
        websites: contact.websites,
        linkedinUrl: contact.linkedin_url,
        address: contact.address,
        notes: contact.notes,
      });
      if (result.permissionState === 'permanently_denied') {
        setPermissionBlocked(true);
      }
      if (result.saved) {
        setStatusNotice(result.message);
        if (result.nativeContactId) {
          await updateMutation.mutateAsync({
            contactId: contact.id,
            payload: { native_contact_id: result.nativeContactId },
          });
        }
      } else {
        setErrorNotice(result.message);
      }
    } finally {
      setNativeBusy(false);
    }
  };

  const handleConfirmNativeSave = () => {
    if (!contact) return;
    const message = contact.native_contact_id
      ? `"${contact.full_name}" was previously exported to your phonebook. Create another new phonebook entry? Existing device contacts will never be overwritten automatically.`
      : `Add "${contact.full_name}" as a new contact in your device address book? Existing phonebook entries will not be overwritten.`;

    Alert.alert('Save to Phone Address Book', message, [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Add Contact', onPress: () => void executeNativeSave() },
    ]);
  };

  const handleExportVcf = async () => {
    if (!contact) return;
    setVcfBusy(true);
    setErrorNotice(null);
    setStatusNotice(null);
    const privacy = {
      share_email_in_vcf: shareEmail,
      share_phone_in_vcf: sharePhone,
      share_company_in_vcf: shareCompany,
      share_address_in_vcf: shareAddress,
      share_notes_in_vcf: shareNotes,
    };
    try {
      const serverVcf = await contactService.downloadContactVcf(contact.id, privacy);
      const res = await exportSavedContactVcf(contact, serverVcf, privacy);
      setStatusNotice(
        res.shared
          ? `Shared privacy-filtered ${res.filename}`
          : `Prepared ${res.filename}`
      );
    } catch {
      const res = await exportSavedContactVcf(contact, undefined, privacy);
      setStatusNotice(`Exported privacy-filtered ${res.filename}`);
    } finally {
      setVcfBusy(false);
    }
  };

  const handleEnrichContact = async () => {
    if (!contact) return;
    setErrorNotice(null);
    setStatusNotice(null);
    try {
      const res = await enrichMutation.mutateAsync({ contact_id: contact.id });
      setEnrichResult(res);
      setShowEnrichModal(true);
    } catch (err) {
      setErrorNotice(err instanceof Error ? err.message : 'Unable to enrich contact.');
    }
  };

  const handleApplyEnrichment = async (selected: EnrichmentSuggestionItem[]) => {
    if (!contact || selected.length === 0) {
      setShowEnrichModal(false);
      return;
    }
    const patch: Record<string, unknown> = {
      enrichment_metadata: {
        provider: enrichResult?.provider ?? 'smartconnect-rule-enrichment',
        confirmed_at: new Date().toISOString(),
        accepted_fields: selected.map((s) => s.field),
      },
    };
    selected.forEach((sug) => {
      patch[sug.field] = sug.suggested_value;
    });
    try {
      await updateMutation.mutateAsync({
        contactId: contact.id,
        payload: patch,
      });
      setShowEnrichModal(false);
      setStatusNotice(`Confirmed & saved ${selected.length} AI suggestion(s).`);
    } catch (err) {
      setErrorNotice(err instanceof Error ? err.message : 'Unable to save enriched contact fields.');
    }
  };

  const handleCheckDuplicates = async () => {
    if (!contact) return;
    setErrorNotice(null);
    setStatusNotice(null);
    try {
      const res = await checkDupMutation.mutateAsync({
        full_name: contact.full_name,
        company_name: contact.company_name,
        emails: contact.emails,
        phones: contact.phones,
        exclude_contact_id: contact.id,
      });
      if (!res.has_duplicates || res.matches.length === 0) {
        setStatusNotice('No duplicate contacts detected for this entry.');
        return;
      }
      setDuplicateMatches(res.matches);
      setShowDuplicateModal(true);
    } catch (err) {
      setErrorNotice(err instanceof Error ? err.message : 'Unable to check duplicates.');
    }
  };

  const openNewInteractionModal = () => {
    setEditingInteractionId(null);
    setInteractionType('meeting');
    setInteractionDateText(new Date().toISOString().slice(0, 16).replace('T', ' '));
    setInteractionLocation('');
    setInteractionNotes('');
    setInteractionError(null);
    setShowInteractionModal(true);
  };

  const openEditInteractionModal = (entry: ContactInteractionRecord) => {
    setEditingInteractionId(entry.id);
    setInteractionType(entry.interaction_type);
    setInteractionDateText(entry.interaction_date.slice(0, 16).replace('T', ' '));
    setInteractionLocation(entry.location ?? '');
    setInteractionNotes(entry.notes);
    setInteractionError(null);
    setShowInteractionModal(true);
  };

  const handleSaveInteraction = async () => {
    setInteractionError(null);
    const trimmedNotes = interactionNotes.trim();
    if (!trimmedNotes && !interactionLocation.trim()) {
      setInteractionError('Enter a location or notes for this interaction.');
      return;
    }
    let isoDate: string | undefined;
    if (interactionDateText.trim()) {
      const parsed = new Date(interactionDateText.trim().replace(' ', 'T'));
      if (Number.isNaN(parsed.getTime())) {
        setInteractionError('Invalid date/time format. Use YYYY-MM-DD HH:MM.');
        return;
      }
      isoDate = parsed.toISOString();
    }

    try {
      if (editingInteractionId) {
        await updateInteractionMutation.mutateAsync({
          interactionId: editingInteractionId,
          payload: {
            interaction_type: interactionType,
            interaction_date: isoDate,
            location: interactionLocation.trim() || null,
            notes: trimmedNotes,
          },
        });
        setStatusNotice('Interaction entry updated.');
      } else {
        await createInteractionMutation.mutateAsync({
          interaction_type: interactionType,
          interaction_date: isoDate,
          location: interactionLocation.trim() || null,
          notes: trimmedNotes,
        });
        setStatusNotice('Interaction recorded privately.');
      }
      setShowInteractionModal(false);
    } catch (err) {
      setInteractionError(err instanceof Error ? err.message : 'Unable to save interaction.');
    }
  };

  const handleDeleteInteraction = (entry: ContactInteractionRecord) => {
    Alert.alert(
      'Delete Interaction',
      'Remove this interaction entry from your private history?',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Delete',
          style: 'destructive',
          onPress: () => {
            void deleteInteractionMutation.mutateAsync(entry.id).then(() => {
              setStatusNotice('Interaction deleted.');
            });
          },
        },
      ]
    );
  };

  const handleDeleteContact = () => {
    if (!contact) return;
    Alert.alert(
      'Delete Saved Contact',
      `Permanently remove "${contact.full_name}" from your SmartConnect vault?`,
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Delete',
          style: 'destructive',
          onPress: () => {
            void deleteMutation.mutateAsync(contact.id).then(() => {
              router.back();
            });
          },
        },
      ]
    );
  };

  if (isLoading) {
    return (
      <ScreenContainer>
        <LoadingView message="Loading contact details..." />
      </ScreenContainer>
    );
  }

  if (error || !contact) {
    return (
      <ScreenContainer>
        <ErrorView
          message={error instanceof Error ? error.message : 'Unable to load saved contact.'}
          onRetry={() => void refetch()}
        />
      </ScreenContainer>
    );
  }

  const cardImageUrl = activeSide === 'front' ? frontImage?.signed_url : backImage?.signed_url;

  return (
    <ScreenContainer>
      <View style={styles.topBar}>
        <Pressable onPress={() => router.back()} style={styles.backBtn}>
          <Ionicons name="arrow-back" size={20} color={COLORS.navy900} />
          <Text style={styles.backText}>Contacts</Text>
        </Pressable>
        <View style={styles.topActions}>
          <Pressable onPress={() => void handleToggleFavorite()} hitSlop={8}>
            <Ionicons
              name={contact.is_favorite ? 'star' : 'star-outline'}
              size={22}
              color={contact.is_favorite ? COLORS.warning : COLORS.textMuted}
            />
          </Pressable>
          <Pressable onPress={() => setEditing((prev) => !prev)} hitSlop={8}>
            <Ionicons
              name={editing ? 'close-circle-outline' : 'create-outline'}
              size={22}
              color={COLORS.blue600}
            />
          </Pressable>
        </View>
      </View>

      <Card variant="navy" style={styles.heroCard}>
        <Text style={styles.heroName}>{contact.full_name}</Text>
        {contact.job_title || contact.company_name ? (
          <Text style={styles.heroRole}>
            {[contact.job_title, contact.company_name].filter(Boolean).join(' • ')}
          </Text>
        ) : null}
        <View style={styles.badgeRow}>
          <StatusBadge label={`Source: ${contact.source}`} tone="navy" />
          {contact.category ? <StatusBadge label={contact.category} tone="blue" /> : null}
          {contact.native_contact_id ? (
            <StatusBadge label="In Phonebook" tone="success" />
          ) : null}
        </View>
        {contact.tags.length > 0 ? (
          <View style={styles.tagRow}>
            {contact.tags.map((tag) => (
              <View key={tag} style={styles.tagPill}>
                <Text style={styles.tagText}>#{tag}</Text>
              </View>
            ))}
          </View>
        ) : null}
      </Card>

      {statusNotice ? (
        <Card style={styles.successCard}>
          <Text style={styles.successText}>{statusNotice}</Text>
        </Card>
      ) : null}

      {errorNotice ? (
        <Card style={styles.errorCard}>
          <Text style={styles.errorText}>{errorNotice}</Text>
          {permissionBlocked ? (
            <Button
              title="Open Device Settings"
              onPress={() => void openDeviceContactSettings()}
              variant="outline"
            />
          ) : null}
        </Card>
      ) : null}

      {editing ? (
        <Card style={styles.sectionCard}>
          <Text style={styles.sectionTitle}>Edit Contact Details</Text>
          <TextField label="Full Name *" value={fullName} onChangeText={setFullName} />
          <TextField label="Designation" value={jobTitle} onChangeText={setJobTitle} />
          <TextField label="Company" value={companyName} onChangeText={setCompanyName} />
          <TextField label="Phone Numbers (one per line)" value={phonesText} onChangeText={setPhonesText} multiline />
          <TextField label="Emails (one per line)" value={emailsText} onChangeText={setEmailsText} autoCapitalize="none" multiline />
          <TextField label="Websites (one per line)" value={websitesText} onChangeText={setWebsitesText} autoCapitalize="none" multiline />
          <TextField label="Address" value={address} onChangeText={setAddress} multiline />
          <TextField label="LinkedIn URL" value={linkedinUrl} onChangeText={setLinkedinUrl} autoCapitalize="none" />
          <CategoryTagPicker
            category={category}
            onChangeCategory={setCategory}
            tags={tags}
            onChangeTags={setTags}
          />
          <TextField label="Personal Notes" value={notes} onChangeText={setNotes} multiline />
          <Button
            title="Save Changes"
            onPress={() => void handleSaveEdits()}
            loading={updateMutation.isPending}
          />
        </Card>
      ) : (
        <Card style={styles.sectionCard}>
          <Text style={styles.sectionTitle}>Contact Information</Text>
          {contact.phones.map((phone, idx) => (
            <Pressable
              key={`ph-${idx}`}
              onPress={() => void Linking.openURL(`tel:${phone}`)}
              style={styles.infoRow}
            >
              <Ionicons name="call-outline" size={18} color={COLORS.blue600} />
              <Text style={styles.infoLink}>{phone}</Text>
            </Pressable>
          ))}
          {contact.emails.map((em, idx) => (
            <Pressable
              key={`em-${idx}`}
              onPress={() => void Linking.openURL(`mailto:${em}`)}
              style={styles.infoRow}
            >
              <Ionicons name="mail-outline" size={18} color={COLORS.blue600} />
              <Text style={styles.infoLink}>{em}</Text>
            </Pressable>
          ))}
          {contact.websites.map((site, idx) => (
            <Pressable
              key={`web-${idx}`}
              onPress={() => void Linking.openURL(site)}
              style={styles.infoRow}
            >
              <Ionicons name="globe-outline" size={18} color={COLORS.blue600} />
              <Text style={styles.infoLink}>{site}</Text>
            </Pressable>
          ))}
          {contact.linkedin_url ? (
            <Pressable
              onPress={() => void Linking.openURL(contact.linkedin_url!)}
              style={styles.infoRow}
            >
              <Ionicons name="logo-linkedin" size={18} color={COLORS.blue600} />
              <Text style={styles.infoLink}>{contact.linkedin_url}</Text>
            </Pressable>
          ) : null}
          {contact.address ? (
            <View style={styles.infoRow}>
              <Ionicons name="location-outline" size={18} color={COLORS.textSecondary} />
              <Text style={styles.infoText}>{contact.address}</Text>
            </View>
          ) : null}
          {contact.notes ? (
            <View style={styles.notesBox}>
              <Text style={styles.notesLabel}>Personal Notes</Text>
              <Text style={styles.infoText}>{contact.notes}</Text>
            </View>
          ) : null}
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 6, flexWrap: 'wrap' }}>
            <Button
              title="AI Enrich Details"
              onPress={() => void handleEnrichContact()}
              variant="outline"
              loading={enrichMutation.isPending}
              icon={<Ionicons name="sparkles-outline" size={16} color={COLORS.blue600} />}
            />
            <Button
              title="Check Duplicates"
              onPress={() => void handleCheckDuplicates()}
              variant="outline"
              loading={checkDupMutation.isPending}
              icon={<Ionicons name="git-compare-outline" size={16} color={COLORS.navy900} />}
            />
          </View>
        </Card>
      )}

      {contact.scanned_card_id ? (
        <Card style={styles.sectionCard}>
          <View style={styles.topBar}>
            <Text style={styles.sectionTitle}>Original Business Card</Text>
            {contact.has_back_image ? (
              <View style={styles.sideTabs}>
                <Pressable
                  onPress={() => setActiveSide('front')}
                  style={[styles.sideTab, activeSide === 'front' && styles.sideTabActive]}
                >
                  <Text style={[styles.sideTabText, activeSide === 'front' && styles.sideTabTextActive]}>
                    Front
                  </Text>
                </Pressable>
                <Pressable
                  onPress={() => setActiveSide('back')}
                  style={[styles.sideTab, activeSide === 'back' && styles.sideTabActive]}
                >
                  <Text style={[styles.sideTabText, activeSide === 'back' && styles.sideTabTextActive]}>
                    Back
                  </Text>
                </Pressable>
              </View>
            ) : null}
          </View>
          {cardImageUrl ? (
            <Image source={{ uri: cardImageUrl }} style={styles.cardImage} resizeMode="contain" />
          ) : (
            <Text style={styles.mutedText}>Original card scan linked ({contact.scanned_card_id}).</Text>
          )}
        </Card>
      ) : null}

      <Card style={styles.sectionCard}>
        <Text style={styles.sectionTitle}>Native Address Book &amp; VCF Export</Text>
        <Button
          title={
            contact.native_contact_id
              ? 'Save Another Copy to Phone Contacts'
              : 'Save to Phone Address Book'
          }
          onPress={handleConfirmNativeSave}
          loading={nativeBusy}
          icon={<Ionicons name="person-add-outline" size={18} color={COLORS.textInverse} />}
        />

        <View style={styles.privacySection}>
          <Text style={styles.notesLabel}>VCF Share Privacy Filter</Text>
          {[
            { label: 'Include Email(s)', value: shareEmail, setter: setShareEmail },
            { label: 'Include Phone(s)', value: sharePhone, setter: setSharePhone },
            { label: 'Include Company & Title', value: shareCompany, setter: setShareCompany },
            { label: 'Include Address', value: shareAddress, setter: setShareAddress },
            { label: 'Include Personal Notes & Tags', value: shareNotes, setter: setShareNotes },
          ].map((row) => (
            <View key={row.label} style={styles.switchRow}>
              <Text style={styles.switchLabel}>{row.label}</Text>
              <Switch value={row.value} onValueChange={row.setter} />
            </View>
          ))}
        </View>

        <Button
          title="Export & Share .vcf Card"
          onPress={() => void handleExportVcf()}
          variant="outline"
          loading={vcfBusy}
          icon={<Ionicons name="share-outline" size={18} color={COLORS.navy900} />}
        />
      </Card>

      <Card style={styles.sectionCard}>
        <View style={styles.topBar}>
          <Text style={styles.sectionTitle}>Interaction History</Text>
          <Button
            title="Log"
            onPress={openNewInteractionModal}
            variant="outline"
            icon={<Ionicons name="add-circle-outline" size={16} color={COLORS.blue600} />}
          />
        </View>
        {interactionsLoading ? (
          <Text style={styles.mutedText}>Loading private interaction notes...</Text>
        ) : !interactions || interactions.length === 0 ? (
          <Text style={styles.mutedText}>
            No meetings or follow-ups recorded yet. All entries stay private to your account.
          </Text>
        ) : (
          interactions.map((entry) => (
            <View
              key={entry.id}
              style={{
                padding: 12,
                borderRadius: RADII.md,
                backgroundColor: COLORS.surface,
                borderWidth: 1,
                borderColor: COLORS.border,
                gap: 4,
              }}
            >
              <View style={styles.topBar}>
                <StatusBadge label={entry.interaction_type.replace('_', ' ').toUpperCase()} tone="blue" />
                <View style={{ flexDirection: 'row', gap: 12 }}>
                  <Pressable onPress={() => openEditInteractionModal(entry)} hitSlop={8}>
                    <Ionicons name="create-outline" size={18} color={COLORS.blue600} />
                  </Pressable>
                  <Pressable onPress={() => handleDeleteInteraction(entry)} hitSlop={8}>
                    <Ionicons name="trash-outline" size={18} color={COLORS.error} />
                  </Pressable>
                </View>
              </View>
              <Text style={{ fontSize: 12, color: COLORS.textMuted, fontWeight: '600' }}>
                {new Date(entry.interaction_date).toLocaleString()}
                {entry.location ? ` • ${entry.location}` : ''}
              </Text>
              {entry.notes ? <Text style={styles.infoText}>{entry.notes}</Text> : null}
            </View>
          ))
        )}
      </Card>

      <Button
        title="Delete Contact"
        onPress={handleDeleteContact}
        variant="ghost"
        loading={deleteMutation.isPending}
        icon={<Ionicons name="trash-outline" size={18} color={COLORS.error} />}
      />

      <EnrichmentReviewModal
        visible={showEnrichModal}
        result={enrichResult}
        onClose={() => setShowEnrichModal(false)}
        onApplySelected={(items) => void handleApplyEnrichment(items)}
        isApplying={updateMutation.isPending}
      />

      <DuplicateResolutionModal
        visible={showDuplicateModal}
        matches={duplicateMatches}
        onCancel={() => setShowDuplicateModal(false)}
        onSaveAsNew={() => setShowDuplicateModal(false)}
        onUpdateExisting={(targetId) => {
          void saveContactMutation
            .mutateAsync({
              full_name: contact.full_name,
              job_title: contact.job_title,
              company_name: contact.company_name,
              category: contact.category ?? null,
              emails: contact.emails,
              phones: contact.phones,
              websites: contact.websites,
              address: contact.address,
              linkedin_url: contact.linkedin_url,
              social_links: contact.social_links,
              tags: contact.tags,
              notes: contact.notes,
              duplicate_action: 'update_existing',
              target_contact_id: targetId,
            })
            .then(() => {
              setShowDuplicateModal(false);
              setStatusNotice('Updated selected existing contact.');
            });
        }}
        onMergeExisting={(targetId, mergeFields) => {
          void saveContactMutation
            .mutateAsync({
              full_name: contact.full_name,
              job_title: contact.job_title,
              company_name: contact.company_name,
              category: contact.category ?? null,
              emails: contact.emails,
              phones: contact.phones,
              websites: contact.websites,
              address: contact.address,
              linkedin_url: contact.linkedin_url,
              social_links: contact.social_links,
              tags: contact.tags,
              notes: contact.notes,
              duplicate_action: 'merge_existing',
              target_contact_id: targetId,
              merge_fields: mergeFields,
            })
            .then(() => {
              setShowDuplicateModal(false);
              setStatusNotice('Merged selected fields cleanly.');
            });
        }}
        isSubmitting={saveContactMutation.isPending}
      />

      <Modal
        visible={showInteractionModal}
        animationType="slide"
        transparent
        onRequestClose={() => setShowInteractionModal(false)}
      >
        <View
          style={{
            flex: 1,
            backgroundColor: 'rgba(6, 14, 27, 0.65)',
            justifyContent: 'flex-end',
          }}
        >
          <View
            style={{
              backgroundColor: COLORS.background,
              borderTopLeftRadius: RADII.lg,
              borderTopRightRadius: RADII.lg,
              padding: SPACING.lg,
              maxHeight: '88%',
              gap: SPACING.sm,
            }}
          >
            <View style={styles.topBar}>
              <Text style={styles.sectionTitle}>
                {editingInteractionId ? 'Edit Interaction' : 'Log Interaction'}
              </Text>
              <Pressable onPress={() => setShowInteractionModal(false)} hitSlop={8}>
                <Ionicons name="close" size={22} color={COLORS.textSecondary} />
              </Pressable>
            </View>
            <ScrollView contentContainerStyle={{ gap: SPACING.sm }}>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: SPACING.xs }}>
                {INTERACTION_TYPES.map((item) => {
                  const active = interactionType === item.key;
                  return (
                    <Pressable
                      key={item.key}
                      onPress={() => setInteractionType(item.key)}
                      style={{
                        paddingHorizontal: 12,
                        paddingVertical: 6,
                        borderRadius: RADII.pill,
                        backgroundColor: active ? COLORS.navy900 : COLORS.surface,
                        borderWidth: 1,
                        borderColor: active ? COLORS.navy900 : COLORS.border,
                      }}
                    >
                      <Text
                        style={{
                          fontSize: 12,
                          fontWeight: '600',
                          color: active ? COLORS.textInverse : COLORS.textSecondary,
                        }}
                      >
                        {item.label}
                      </Text>
                    </Pressable>
                  );
                })}
              </View>
              <TextField
                label="Date & Time (YYYY-MM-DD HH:MM)"
                value={interactionDateText}
                onChangeText={setInteractionDateText}
                placeholder="2026-12-13 18:30"
              />
              <TextField
                label="Location"
                value={interactionLocation}
                onChangeText={setInteractionLocation}
                placeholder="e.g. Hyderabad Tech Hub, Zoom Call"
              />
              <TextField
                label="Notes"
                value={interactionNotes}
                onChangeText={setInteractionNotes}
                placeholder="Key topics discussed and next steps..."
                multiline
              />
              {interactionError ? <Text style={styles.errorText}>{interactionError}</Text> : null}
              <Button
                title={editingInteractionId ? 'Update Interaction' : 'Save Interaction'}
                onPress={() => void handleSaveInteraction()}
                loading={createInteractionMutation.isPending || updateInteractionMutation.isPending}
              />
            </ScrollView>
          </View>
        </View>
      </Modal>
    </ScreenContainer>
  );
}

const styles = StyleSheet.create({
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  backBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 4,
  },
  backText: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  topActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.md,
  },
  heroCard: {
    gap: SPACING.xs,
  },
  heroName: {
    ...TYPOGRAPHY.title,
    color: COLORS.textInverse,
  },
  heroRole: {
    ...TYPOGRAPHY.body,
    color: COLORS.textInverseMuted,
  },
  badgeRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
    marginTop: 4,
  },
  tagRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
    marginTop: SPACING.xs,
  },
  tagPill: {
    backgroundColor: COLORS.navy700,
    paddingHorizontal: SPACING.sm,
    paddingVertical: 3,
    borderRadius: RADII.pill,
  },
  tagText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.cyan400,
  },
  successCard: {
    backgroundColor: COLORS.successSoft,
    borderColor: COLORS.success,
  },
  successText: {
    ...TYPOGRAPHY.caption,
    color: '#065F46',
    fontWeight: '600',
  },
  errorCard: {
    gap: SPACING.sm,
    backgroundColor: COLORS.errorSoft,
    borderColor: COLORS.error,
  },
  errorText: {
    ...TYPOGRAPHY.caption,
    color: '#991B1B',
  },
  sectionCard: {
    gap: SPACING.sm,
  },
  sectionTitle: {
    ...TYPOGRAPHY.subtitle,
    color: COLORS.navy900,
  },
  infoRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.sm,
    paddingVertical: 3,
  },
  infoLink: {
    ...TYPOGRAPHY.body,
    color: COLORS.blue600,
    flex: 1,
  },
  infoText: {
    ...TYPOGRAPHY.body,
    color: COLORS.textPrimary,
    flex: 1,
  },
  notesBox: {
    marginTop: SPACING.xs,
    padding: SPACING.sm,
    borderRadius: RADII.sm,
    backgroundColor: COLORS.surfaceAlt,
    gap: 2,
  },
  notesLabel: {
    fontSize: 12.5,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  sideTabs: {
    flexDirection: 'row',
    gap: SPACING.xs,
  },
  sideTab: {
    paddingHorizontal: SPACING.md,
    paddingVertical: 5,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.surfaceAlt,
  },
  sideTabActive: {
    backgroundColor: COLORS.navy900,
  },
  sideTabText: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.textSecondary,
  },
  sideTabTextActive: {
    color: COLORS.textInverse,
  },
  cardImage: {
    width: '100%',
    height: 185,
    borderRadius: RADII.md,
    backgroundColor: COLORS.navy900,
  },
  mutedText: {
    ...TYPOGRAPHY.caption,
    color: COLORS.textMuted,
  },
  privacySection: {
    gap: 4,
    paddingTop: SPACING.xs,
  },
  switchRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 2,
  },
  switchLabel: {
    fontSize: 13.5,
    color: COLORS.textSecondary,
  },
});
