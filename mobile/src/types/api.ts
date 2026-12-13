export interface DependencyCheck {
  configured: boolean;
  status: string;
  detail: string;
}

export interface BackendHealthResponse {
  status: 'healthy' | 'degraded';
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  uptime_seconds: number;
  checks: Record<string, DependencyCheck>;
}

export interface BackendStatusResponse {
  service: string;
  version: string;
  environment: string;
  phase: string;
  python_version: string;
  ready: boolean;
  capabilities: Record<string, boolean>;
}

export interface PublicConfigResponse {
  app_name: string;
  app_version: string;
  environment: string;
  api_v1_prefix: string;
  integrations: Record<string, boolean>;
  features: Record<string, unknown>;
}

export type OnboardingStep =
  | 'welcome'
  | 'profile'
  | 'business_card'
  | 'privacy'
  | 'completed';

export type ProfileVisibility = 'private' | 'connections_only' | 'public';
export type CardTheme = 'navy' | 'electric_blue' | 'slate' | 'light';
export type LayoutStyle = 'modern' | 'classic' | 'minimal';
export type FontStyle = 'modern_sans' | 'classic_serif' | 'mono_tech';

export interface PersonalProfile {
  id: string;
  user_id: string;
  full_name: string | null;
  avatar_url: string | null;
  phone: string | null;
  bio: string | null;
  headline?: string | null;
  industry?: string | null;
  location?: string | null;
  skills?: string[];
  experience?: Record<string, unknown>[];
  locale: string;
  timezone: string;
  device_contacts_consent: boolean;
  device_contacts_consent_at: string | null;
  onboarding_completed: boolean;
  onboarding_step: OnboardingStep;
  onboarding_completed_at: string | null;
  marketing_opt_in: boolean;
  analytics_consent: boolean;
  profile_visibility_default: ProfileVisibility;
  is_discoverable?: boolean;
  notification_preferences?: Record<string, boolean>;
  created_at: string;
  updated_at: string;
}

export interface BusinessProfile {
  id: string;
  user_id: string;
  profile_label: string;
  display_name: string;
  headline?: string | null;
  job_title: string | null;
  company_name: string | null;
  department: string | null;
  office_location: string | null;
  industry?: string | null;
  skills?: string[];
  experience_summary?: string | null;
  work_email: string | null;
  work_phone: string | null;
  website_url: string | null;
  linkedin_url: string | null;
  bio: string | null;
  is_default: boolean;
  public_slug: string | null;
  is_public: boolean;
  visibility_scope?: ProfileVisibility;
  is_discoverable?: boolean;
  card_theme: CardTheme;
  accent_color: string;
  layout_style: LayoutStyle;
  font_style: FontStyle;
  brand_tagline: string | null;
  logo_url: string | null;
  show_email: boolean;
  show_phone: boolean;
  show_website: boolean;
  show_linkedin: boolean;
  show_bio: boolean;
  show_company: boolean;
  show_location?: boolean;
  show_skills?: boolean;
  show_experience?: boolean;
  allow_vcf_download: boolean;
  created_at: string;
  updated_at: string;
}

export type BusinessProfileInput = Omit<
  BusinessProfile,
  'id' | 'user_id' | 'created_at' | 'updated_at'
>;

export interface PublicBusinessProfile {
  id: string;
  public_slug: string | null;
  display_name: string;
  headline?: string | null;
  job_title: string | null;
  company_name: string | null;
  department: string | null;
  office_location: string | null;
  industry?: string | null;
  skills?: string[];
  experience_summary?: string | null;
  work_email: string | null;
  work_phone: string | null;
  website_url: string | null;
  linkedin_url: string | null;
  bio: string | null;
  avatar_url?: string | null;
  card_theme: CardTheme;
  accent_color: string;
  layout_style: LayoutStyle;
  font_style: FontStyle;
  brand_tagline: string | null;
  logo_url: string | null;
  allow_vcf_download: boolean;
  updated_at: string;
}

export interface DiscoverableProfileCard {
  profile_id: string;
  public_slug: string;
  display_name: string;
  headline: string | null;
  job_title: string | null;
  company_name: string | null;
  industry: string | null;
  office_location: string | null;
  skills: string[];
  bio: string | null;
  avatar_url: string | null;
  card_theme: CardTheme;
  accent_color: string;
}

export interface DiscoverProfessionalsResponse {
  items: DiscoverableProfileCard[];
  total_count: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export type CaptureSource = 'camera' | 'gallery' | 'mixed';
export type ScanProcessingStatus = 'pending' | 'processing' | 'completed' | 'failed';
export type CardSide = 'front' | 'back';

export interface CapturedCardSide {
  side: CardSide;
  uri: string;
  mimeType: 'image/jpeg' | 'image/png';
  fileName: string;
  fileSizeBytes: number | null;
  width: number | null;
  height: number | null;
  source: 'camera' | 'gallery';
}

export interface PreparedCardScan {
  front: CapturedCardSide;
  back: CapturedCardSide | null;
  captureSource: CaptureSource;
  capturedAt: string;
}

export interface ScannedCardRecord {
  id: string;
  user_id: string;
  storage_bucket: string;
  storage_path: string;
  mime_type: string;
  file_size_bytes: number | null;
  back_storage_path: string | null;
  back_mime_type: string | null;
  back_file_size_bytes: number | null;
  capture_source: CaptureSource;
  front_width_px: number | null;
  front_height_px: number | null;
  back_width_px: number | null;
  back_height_px: number | null;
  image_sha256?: string | null;
  back_image_sha256?: string | null;
  processing_status: ScanProcessingStatus;
  error_message?: string | null;
  retry_count?: number;
  last_processed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export type ConfidenceLevel = 'high' | 'medium' | 'low';
export type ReviewStatus = 'unreviewed' | 'confirmed' | 'discarded';

export interface FieldConfidenceEntry {
  value?: string | string[] | null;
  score: number;
  level: ConfidenceLevel;
  evidence: string[];
  source_side: 'front' | 'back' | 'both' | 'none';
  validation_status?: 'valid' | 'warning' | 'error' | 'unverified';
  validation_message?: string | null;
  needs_confirmation?: boolean;
  confirmation_reason?: string | null;
  candidates?: string[];
}

export interface ValidationIssueItem {
  field: string;
  severity: 'info' | 'warning' | 'error';
  message: string;
}

export interface FieldConflictItem {
  field: string;
  front_value: string | null;
  back_value: string | null;
  chosen_value: string | null;
  reason: string;
}

export interface OCRBlockItem {
  side?: 'front' | 'back';
  text: string;
  confidence: number | null;
  bounding_box: number[] | null;
  polygon?: number[][] | null;
  line_index?: number;
  block_index?: number;
}

export interface OCRResultsRecord {
  scan_id: string;
  processing_status: ScanProcessingStatus;
  ocr_provider: string | null;
  raw_ocr_text: string | null;
  ocr_blocks: OCRBlockItem[];
  ocr_warnings: string[];
  error_message: string | null;
  last_processed_at: string | null;
}

export interface ExtractedContactRecord {
  id: string;
  user_id: string;
  scanned_card_id: string;
  full_name: string | null;
  first_name: string | null;
  last_name: string | null;
  job_title: string | null;
  company_name: string | null;
  company_tagline: string | null;
  emails: string[];
  phones: string[];
  websites: string[];
  address: string | null;
  linkedin_url: string | null;
  social_links: string[];
  additional_info: string[];
  raw_ocr_text: string | null;
  ocr_blocks: OCRBlockItem[];
  ocr_warnings: string[];
  validation_issues: ValidationIssueItem[];
  conflicts: FieldConflictItem[];
  field_confidence: Record<string, FieldConfidenceEntry>;
  overall_confidence: number | null;
  overall_confidence_level: ConfidenceLevel;
  ocr_provider: string | null;
  extraction_provider: string | null;
  review_status: ReviewStatus;
  created_at: string;
  updated_at: string;
}

export interface ProcessScanPayload {
  front_ocr_lines?: string[] | null;
  back_ocr_lines?: string[] | null;
  client_ocr_provider?: string;
  force_reprocess?: boolean;
}

export interface UpdateExtractedContactPayload {
  full_name?: string | null;
  first_name?: string | null;
  last_name?: string | null;
  job_title?: string | null;
  company_name?: string | null;
  company_tagline?: string | null;
  emails?: string[];
  phones?: string[];
  websites?: string[];
  address?: string | null;
  linkedin_url?: string | null;
  social_links?: string[];
  additional_info?: string[];
  review_status?: ReviewStatus;
}

export interface SignedCardImageResponse {
  scan_id: string;
  side: 'front' | 'back';
  signed_url: string;
  expires_in_seconds: number;
}

export type ContactSource = 'card_scan' | 'manual_entry' | 'exchange';
export type DuplicateAction = 'check' | 'create_new' | 'update_existing' | 'merge_existing';

export const CONTACT_CATEGORIES = [
  'Clients',
  'Investors',
  'Developers',
  'Colleagues',
  'Suppliers',
  'Friends',
] as const;

export type ContactCategory = (typeof CONTACT_CATEGORIES)[number];
export type ContactSortBy = 'recent' | 'alphabetical_asc' | 'alphabetical_desc' | 'updated';
export type InteractionType =
  | 'meeting'
  | 'call'
  | 'email'
  | 'conference'
  | 'coffee'
  | 'follow_up'
  | 'other';

export interface VcfPrivacyOptions {
  share_email_in_vcf: boolean;
  share_phone_in_vcf: boolean;
  share_company_in_vcf: boolean;
  share_address_in_vcf: boolean;
  share_notes_in_vcf: boolean;
}

export interface SavedContactRecord extends VcfPrivacyOptions {
  id: string;
  user_id: string;
  extracted_contact_id: string | null;
  scanned_card_id: string | null;
  full_name: string;
  first_name: string | null;
  last_name: string | null;
  job_title: string | null;
  company_name: string | null;
  company_tagline: string | null;
  category?: ContactCategory | null;
  primary_email: string | null;
  primary_phone: string | null;
  emails: string[];
  phones: string[];
  normalized_emails: string[];
  normalized_phones: string[];
  website_url: string | null;
  websites: string[];
  address: string | null;
  linkedin_url: string | null;
  social_links: string[];
  notes: string | null;
  tags: string[];
  source: ContactSource;
  native_contact_id: string | null;
  confirmed_fields: Record<string, unknown>;
  enrichment_metadata?: Record<string, unknown>;
  is_favorite: boolean;
  has_front_image: boolean;
  has_back_image: boolean;
  created_at: string;
  updated_at: string;
}

export interface SavedContactCreatePayload extends Partial<VcfPrivacyOptions> {
  extracted_contact_id?: string | null;
  scanned_card_id?: string | null;
  full_name: string;
  first_name?: string | null;
  last_name?: string | null;
  job_title?: string | null;
  company_name?: string | null;
  company_tagline?: string | null;
  category?: ContactCategory | null;
  emails?: string[];
  phones?: string[];
  websites?: string[];
  address?: string | null;
  linkedin_url?: string | null;
  social_links?: string[];
  notes?: string | null;
  tags?: string[];
  source?: ContactSource;
  native_contact_id?: string | null;
  confirmed_uncertain_fields?: string[];
  enrichment_metadata?: Record<string, unknown>;
  duplicate_action?: DuplicateAction;
  target_contact_id?: string | null;
  merge_fields?: string[];
  is_favorite?: boolean;
}

export interface SavedContactUpdatePayload extends Partial<VcfPrivacyOptions> {
  full_name?: string;
  first_name?: string | null;
  last_name?: string | null;
  job_title?: string | null;
  company_name?: string | null;
  company_tagline?: string | null;
  category?: ContactCategory | null;
  emails?: string[];
  phones?: string[];
  websites?: string[];
  address?: string | null;
  linkedin_url?: string | null;
  social_links?: string[];
  notes?: string | null;
  tags?: string[];
  native_contact_id?: string | null;
  enrichment_metadata?: Record<string, unknown>;
  is_favorite?: boolean;
}

export interface DuplicateCheckPayload {
  full_name?: string | null;
  company_name?: string | null;
  emails?: string[];
  phones?: string[];
  exclude_contact_id?: string | null;
}

export interface DuplicateMatchItem {
  contact: SavedContactRecord;
  match_reasons: string[];
  match_details?: string[];
  score: number;
}

export interface DuplicateCheckResult {
  has_duplicates: boolean;
  matches: DuplicateMatchItem[];
}

export interface ContactEnrichmentPayload {
  contact_id?: string | null;
  full_name?: string | null;
  job_title?: string | null;
  company_name?: string | null;
  company_tagline?: string | null;
  category?: ContactCategory | null;
  emails?: string[];
  phones?: string[];
  websites?: string[];
  address?: string | null;
  linkedin_url?: string | null;
  social_links?: string[];
  tags?: string[];
  notes?: string | null;
}

export interface EnrichmentFactItem {
  field: string;
  label: string;
  value: unknown;
  source: 'extracted_or_user';
}

export interface EnrichmentSuggestionItem {
  id: string;
  field: string;
  label: string;
  current_value: unknown;
  suggested_value: unknown;
  rationale: string;
  suggestion_type: 'formatting' | 'classification' | 'categorization';
  confidence: 'high' | 'medium';
  requires_confirmation: boolean;
}

export interface ContactEnrichmentResult {
  provider: string;
  facts: EnrichmentFactItem[];
  suggestions: EnrichmentSuggestionItem[];
  suggested_category: ContactCategory | null;
  suggested_tags: string[];
  warnings: string[];
  requires_user_confirmation: boolean;
}

export interface FacetCountItem {
  name: string;
  count: number;
}

export interface ContactFacetsResult {
  predefined_categories: FacetCountItem[];
  custom_tags: FacetCountItem[];
  total_contacts: number;
}

export interface ContactInteractionRecord {
  id: string;
  user_id: string;
  contact_id: string;
  interaction_type: InteractionType;
  interaction_date: string;
  location: string | null;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface ContactInteractionCreatePayload {
  interaction_type: InteractionType;
  interaction_date?: string | null;
  location?: string | null;
  notes: string;
}

export interface ContactInteractionUpdatePayload {
  interaction_type?: InteractionType;
  interaction_date?: string | null;
  location?: string | null;
  notes?: string;
}

export type RawConnectionStatus = 'pending' | 'accepted' | 'rejected' | 'cancelled';
export type RelationshipStatus =
  | 'not_connected'
  | 'request_sent'
  | 'request_received'
  | 'connected'
  | 'request_rejected'
  | 'request_cancelled';
export type ConnectionDirection = 'incoming' | 'outgoing';

export interface ProfileConnectionStatus {
  profile_id: string;
  connection_id: string | null;
  relationship_status: RelationshipStatus;
  raw_status: RawConnectionStatus | null;
  direction: ConnectionDirection | null;
  can_connect: boolean;
}

export interface ConnectionSummaryItem {
  id: string;
  status: RawConnectionStatus;
  relationship_status: RelationshipStatus;
  direction: ConnectionDirection;
  note: string | null;
  my_shared_profile_id: string | null;
  peer_shared_profile_id: string | null;
  peer_discover_profile_id: string | null;
  peer_display_name: string;
  peer_headline: string | null;
  peer_job_title: string | null;
  peer_company_name: string | null;
  peer_industry: string | null;
  peer_avatar_url: string | null;
  responded_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConnectionListResponse {
  items: ConnectionSummaryItem[];
  total_count: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface ConnectionDetailResponse {
  connection: ConnectionSummaryItem;
  peer_shared_profile: PublicBusinessProfile | null;
  my_shared_profile: BusinessProfile | null;
}

export interface ConnectionCreatePayload {
  recipient_profile_id: string;
  shared_profile_id?: string | null;
  note?: string | null;
}

