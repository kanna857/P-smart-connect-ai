import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';

import { COLORS, RADII, SPACING, TYPOGRAPHY } from '@/src/constants/theme';
import { CONTACT_CATEGORIES, type ContactCategory } from '@/src/types/api';

interface CategoryTagPickerProps {
  category: ContactCategory | null;
  onChangeCategory: (category: ContactCategory | null) => void;
  tags: string[];
  onChangeTags: (tags: string[]) => void;
  label?: string;
}

export function CategoryTagPicker({
  category,
  onChangeCategory,
  tags,
  onChangeTags,
  label = 'Category & Smart Tags',
}: CategoryTagPickerProps) {
  const [draftTag, setDraftTag] = useState('');

  const handleAddTag = () => {
    const cleaned = draftTag.trim().replace(/^#/, '');
    if (!cleaned) return;
    const exists = tags.some((t) => t.toLowerCase() === cleaned.toLowerCase());
    if (!exists) {
      onChangeTags([...tags, cleaned]);
    }
    setDraftTag('');
  };

  const handleRemoveTag = (tagToRemove: string) => {
    onChangeTags(tags.filter((t) => t !== tagToRemove));
  };

  return (
    <View style={styles.container}>
      <Text style={styles.heading}>{label}</Text>
      <View style={styles.chipWrap}>
        {CONTACT_CATEGORIES.map((item) => {
          const active = category === item;
          return (
            <Pressable
              key={item}
              onPress={() => onChangeCategory(active ? null : item)}
              style={[styles.catChip, active ? styles.catChipActive : undefined]}
            >
              <Text style={[styles.catText, active ? styles.catTextActive : undefined]}>
                {item}
              </Text>
            </Pressable>
          );
        })}
      </View>

      <View style={styles.tagInputRow}>
        <TextInput
          value={draftTag}
          onChangeText={setDraftTag}
          onSubmitEditing={handleAddTag}
          placeholder="Add custom tag (e.g. vip, fintech)"
          placeholderTextColor={COLORS.textMuted}
          returnKeyType="done"
          style={styles.tagInput}
        />
        <Pressable onPress={handleAddTag} style={styles.addTagBtn}>
          <Ionicons name="add" size={18} color={COLORS.textInverse} />
          <Text style={styles.addTagText}>Tag</Text>
        </Pressable>
      </View>

      {tags.length > 0 ? (
        <View style={styles.chipWrap}>
          {tags.map((tag) => (
            <Pressable
              key={tag}
              onPress={() => handleRemoveTag(tag)}
              style={styles.tagChip}
            >
              <Text style={styles.tagText}>#{tag}</Text>
              <Ionicons name="close-circle" size={14} color={COLORS.blue600} />
            </Pressable>
          ))}
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    gap: SPACING.xs,
  },
  heading: {
    ...TYPOGRAPHY.caption,
    fontWeight: '700',
    color: COLORS.navy900,
  },
  chipWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: SPACING.xs,
  },
  catChip: {
    paddingHorizontal: SPACING.sm + 2,
    paddingVertical: 6,
    borderRadius: RADII.pill,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  catChipActive: {
    backgroundColor: COLORS.navy900,
    borderColor: COLORS.navy900,
  },
  catText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.textSecondary,
  },
  catTextActive: {
    color: COLORS.textInverse,
  },
  tagInputRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: SPACING.xs,
    marginTop: 2,
  },
  tagInput: {
    flex: 1,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: RADII.md,
    paddingHorizontal: SPACING.sm + 2,
    paddingVertical: 8,
    fontSize: 13.5,
    color: COLORS.textPrimary,
  },
  addTagBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: COLORS.blue600,
    paddingHorizontal: SPACING.sm + 4,
    paddingVertical: 9,
    borderRadius: RADII.md,
  },
  addTagText: {
    fontSize: 12.5,
    fontWeight: '700',
    color: COLORS.textInverse,
  },
  tagChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: COLORS.blueSoft,
    borderWidth: 1,
    borderColor: COLORS.blueBorder,
    borderRadius: RADII.pill,
    paddingHorizontal: SPACING.sm,
    paddingVertical: 4,
  },
  tagText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.blue600,
  },
});
