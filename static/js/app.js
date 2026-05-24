/**
 * Jewelry Virtual Try-On - Frontend Application
 * Handles catalog browsing, image upload, single-item selection, and try-on interaction.
 */

class JewelryTryOnApp {
    constructor() {
        // State
        this.selectedCategory = 'all';
        this.selectedItem = null; // {id, category, ...item} or null
        this.uploadedImage = null;
        this.catalog = {};
        this.lastResult = null;

        // Dimension config per category
        this.dimConfig = {
            rings: [
                { key: 'band_width_mm', label: 'Band Width', min: 2, max: 15, step: 0.5, default: 5 },
            ],
            necklaces: [
                { key: 'width_mm', label: 'Pendant Width', min: 5, max: 40, step: 0.5, default: 20 },
                { key: 'height_mm', label: 'Pendant Height', min: 5, max: 40, step: 0.5, default: 15 },
            ],
            bracelets: [
                { key: 'width_mm', label: 'Bracelet Width', min: 2, max: 30, step: 0.5, default: 10 },
            ],
            earrings: [
                { key: 'width_mm', label: 'Earring Width', min: 2, max: 50, step: 0.5, default: 10 },
                { key: 'height_mm', label: 'Earring Height', min: 2, max: 50, step: 0.5, default: 15 },
            ],
        };
        this.dimensions = {}; // current dimension values per category

        // DOM Elements
        this.elements = {
            jewelryGrid: document.getElementById('jewelry-grid'),
            uploadArea: document.getElementById('upload-area'),
            photoInput: document.getElementById('photo-input'),
            photoPreview: document.getElementById('photo-preview'),
            previewContainer: document.getElementById('preview-container'),
            btnBrowse: document.getElementById('btn-browse'),
            btnRemovePhoto: document.getElementById('btn-remove-photo'),
            btnTryon: document.getElementById('btn-tryon'),
            btnDownload: document.getElementById('btn-download'),
            btnRetry: document.getElementById('btn-retry'),
            stepResult: document.getElementById('step-result'),
            stepDimensions: document.getElementById('step-dimensions'),
            dimensionsPanel: document.getElementById('dimensions-panel'),
            resultOriginal: document.getElementById('result-original'),
            resultOutput: document.getElementById('result-output'),
            resultInfo: document.getElementById('result-info'),
            // Modal elements
            errorModal: document.getElementById('error-modal'),
            modalErrorMessage: document.getElementById('modal-error-message'),
            btnModalClose: document.getElementById('btn-modal-close'),
            // Upload guidelines
            uploadGuidelines: document.getElementById('upload-guidelines'),
        };

        this.init();
    }

    async init() {
        this.bindEvents();
        this.renderUploadGuidelines();
        try {
            await this.loadCatalog();
        } catch (e) {
            console.error('Catalog load failed:', e);
        }
        this.renderDimensions();
        this.updateTryOnButton();
    }

    // ── Event Binding ──────────────────────────────────────────

    bindEvents() {
        // Category tabs
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                this.selectedCategory = btn.dataset.category;
                this.renderCatalog();
                this.renderUploadGuidelines();
                this.renderDimensions();
                this.updateTryOnButton();
            });
        });

        // Upload area
        this.elements.uploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            this.elements.uploadArea.classList.add('dragover');
        });

        this.elements.uploadArea.addEventListener('dragleave', () => {
            this.elements.uploadArea.classList.remove('dragover');
        });

        this.elements.uploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            this.elements.uploadArea.classList.remove('dragover');
            if (e.dataTransfer.files.length > 0) {
                this.handleImageUpload(e.dataTransfer.files[0]);
            }
        });

        this.elements.btnBrowse.addEventListener('click', () => {
            this.elements.photoInput.click();
        });

        this.elements.photoInput.addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                this.handleImageUpload(e.target.files[0]);
            }
        });

        this.elements.btnRemovePhoto.addEventListener('click', () => {
            this.removeImage();
        });

        // Try-on button
        this.elements.btnTryon.addEventListener('click', () => {
            this.processTryOn();
        });

        // Download button
        this.elements.btnDownload.addEventListener('click', () => {
            this.downloadResult();
        });

        // Retry button
        this.elements.btnRetry.addEventListener('click', () => {
            this.resetTryOn();
        });

        // Modal close
        this.elements.btnModalClose.addEventListener('click', () => {
            this.hideError();
        });

        // Close modal on overlay click
        this.elements.errorModal.addEventListener('click', (e) => {
            if (e.target === this.elements.errorModal) {
                this.hideError();
            }
        });

        // Close modal on Escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && this.elements.errorModal.style.display !== 'none') {
                this.hideError();
            }
        });
    }

    // ── Catalog ────────────────────────────────────────────────

    async loadCatalog() {
        try {
            const response = await fetch('/api/catalog');
            if (!response.ok) throw new Error('Failed to load catalog');
            const data = await response.json();
            this.catalog = data.categories;
            this.renderCatalog();
        } catch (error) {
            console.error('Error loading catalog:', error);
            this.elements.jewelryGrid.innerHTML =
                '<div class="loading-spinner">Failed to load catalog. Please refresh.</div>';
        }
    }

    renderCatalog() {
        const grid = this.elements.jewelryGrid;

        // "all" shows items from every category
        let items;
        if (this.selectedCategory === 'all') {
            items = [];
            for (const cat of ['rings', 'bracelets', 'necklaces', 'earrings']) {
                const catItems = (this.catalog[cat] || []).map(item => ({
                    ...item, _category: cat
                }));
                items = items.concat(catItems);
            }
        } else {
            items = (this.catalog[this.selectedCategory] || []).map(item => ({
                ...item, _category: this.selectedCategory
            }));
        }

        if (items.length === 0) {
            grid.innerHTML = '<div class="loading-spinner">No items available</div>';
            return;
        }

        const categoryIcons = {
            rings: '💍', bracelets: '⌚', necklaces: '📿', earrings: '✨'
        };

        grid.innerHTML = items.map(item => {
            const isSelected = this.selectedItem && this.selectedItem.id === item.id;
            return `
            <div class="jewelry-card ${isSelected ? 'selected' : ''}"
                 data-id="${item.id}"
                 data-category="${item._category}"
                 onclick="app.selectItem('${item.id}', '${item._category}')">
                <img src="${item.image_url}" alt="${item.name}" loading="lazy">
                ${this.selectedCategory === 'all' ? `<span class="card-category-badge">${categoryIcons[item._category] || ''} ${item._category}</span>` : ''}
                ${isSelected ? '<span class="card-check">✓</span>' : ''}
                <div class="item-name">${item.name}</div>
                <div class="item-desc">${item.description}</div>
                ${item.price ? `<div class="item-price">$${item.price.toFixed(2)}</div>` : ''}
            </div>
        `}).join('');
    }

    // ── Upload Guidelines ──────────────────────────────────────

    renderUploadGuidelines() {
        const container = this.elements.uploadGuidelines;
        if (!container) return;

        // Determine which category to show guidelines for
        const cat = this.selectedItem
            ? this.selectedItem._category
            : (this.selectedCategory !== 'all' ? this.selectedCategory : null);

        const guidelines = {
            rings: {
                icon: '💍',
                title: 'Ring Try-On Tips',
                items: [
                    { icon: '🖐️', text: 'Show your <strong>open hand</strong> with fingers slightly spread' },
                    { icon: '💡', text: 'Use <strong>good lighting</strong> — avoid shadows on your hand' },
                    { icon: '📐', text: 'Hold your hand <strong>flat</strong> and parallel to the camera' },
                    { icon: '📏', text: 'Keep a <strong>distance of 30–50 cm</strong> from the camera' },
                    { icon: '✋', text: 'Make sure your <strong>target finger is clearly visible</strong>' },
                ],
            },
            necklaces: {
                icon: '📿',
                title: 'Necklace Try-On Tips',
                items: [
                    { icon: '👤', text: 'Take a <strong>upper-body photo</strong> showing your neck and chest' },
                    { icon: '💡', text: 'Use <strong>good, even lighting</strong> — avoid harsh shadows' },
                    { icon: '📸', text: 'Look <strong>straight at the camera</strong> for best results' },
                    { icon: '👕', text: 'Wear a <strong>simple top</strong> — avoid busy patterns near the neck' },
                    { icon: '📏', text: 'Keep a <strong>distance of 50–80 cm</strong> from the camera' },
                ],
            },
            bracelets: {
                icon: '⌚',
                title: 'Bracelet Try-On Tips',
                items: [
                    { icon: '🖐️', text: 'Show your <strong>wrist clearly</strong> on a flat surface or in the air' },
                    { icon: '💡', text: 'Use <strong>good lighting</strong> — avoid shadows on your wrist' },
                    { icon: '📐', text: 'Keep your wrist <strong>parallel to the camera</strong>' },
                    { icon: '✋', text: 'Remove other bracelets or watches for <strong>best results</strong>' },
                    { icon: '📏', text: 'Keep a <strong>distance of 30–50 cm</strong> from the camera' },
                ],
            },
            earrings: {
                icon: '✨',
                title: 'Earring Try-On Tips',
                items: [
                    { icon: '🤳', text: 'Take a <strong>clear selfie</strong> showing both ears' },
                    { icon: '💇', text: 'Keep your <strong>hair away from your ears</strong> for best results' },
                    { icon: '💡', text: 'Use <strong>good, even lighting</strong> — avoid shadows on face' },
                    { icon: '📸', text: 'Look <strong>straight at the camera</strong> or slightly to the side' },
                    { icon: '📏', text: 'Keep a <strong>distance of 40–60 cm</strong> from the camera' },
                ],
            },
        };

        if (!cat) {
            // "All" tab — show a general summary
            container.innerHTML = `
                <div class="guideline-card guideline-all">
                    <div class="guideline-title">📸 Photo Tips for Best Results</div>
                    <div class="guideline-items">
                        <div class="guideline-item"><span class="gi-icon">💍</span> <span>For Ring: Open hand, fingers spread, good lighting</span></div>
                        <div class="guideline-item"><span class="gi-icon">📿</span> <span>For Necklace: Upper-body photo, shoulders, neck & chest visible</span></div>
                        <div class="guideline-item"><span class="gi-icon">⌚</span> <span>For Bracelet: Wrist clearly visible, flat & parallel</span></div>
                        <div class="guideline-item"><span class="gi-icon">✨</span> <span>For Earring: Clear selfie, hair away from ears</span></div>
                    </div>
                </div>`;
            return;
        }

        const g = guidelines[cat];
        if (!g) return;

        container.innerHTML = `
            <div class="guideline-card">
                <div class="guideline-title">${g.icon} ${g.title}</div>
                <div class="guideline-items">
                    ${g.items.map(item => `
                        <div class="guideline-item">
                            <span class="gi-icon">${item.icon}</span>
                            <span class="gi-text">${item.text}</span>
                        </div>
                    `).join('')}
                </div>
            </div>`;
    }

    // ── Single Item Selection ──────────────────────────────────

    selectItem(itemId, itemCategory) {
        const cat = itemCategory || this.selectedCategory;
        if (cat === 'all' && !itemCategory) return;

        // Find item
        const items = this.catalog[cat] || [];
        const item = items.find(i => i.id === itemId);
        if (!item) return;

        // Toggle: if already selected, deselect
        if (this.selectedItem && this.selectedItem.id === itemId) {
            this.selectedItem = null;
        } else {
            // Select new item
            this.selectedItem = {
                ...item,
                _category: cat,
            };
            // Set dimension defaults for this category
            this.setDimensionDefaults(item, cat);
        }

        this.renderCatalog();
        this.renderUploadGuidelines();
        this.renderDimensions();
        this.updateTryOnButton();
    }

    setDimensionDefaults(item, category) {
        const cat = category || item._category || this.selectedCategory;
        if (!this.dimensions[cat]) this.dimensions[cat] = {};
        const configs = this.dimConfig[cat] || [];
        configs.forEach(cfg => {
            let val = cfg.default;
            if (cfg.key === 'width_mm' && item.width_mm) val = item.width_mm;
            if (cfg.key === 'height_mm' && item.height_mm) val = item.height_mm;
            if (cfg.key === 'band_width_mm' && item.band_width_mm) val = item.band_width_mm;
            this.dimensions[cat][cfg.key] = val;
        });
    }

    // ── Image Upload ───────────────────────────────────────────

    handleImageUpload(file) {
        if (!file.type.startsWith('image/')) {
            this.showError('Please upload an image file (JPG, PNG, or WebP)');
            return;
        }

        if (file.size > 10 * 1024 * 1024) {
            this.showError('Image must be less than 10MB');
            return;
        }

        this.uploadedImage = file;

        // Show preview
        const reader = new FileReader();
        reader.onload = (e) => {
            this.elements.photoPreview.src = e.target.result;
            this.elements.previewContainer.style.display = 'block';
            this.elements.uploadArea.querySelector('.upload-content').style.display = 'none';
        };
        reader.readAsDataURL(file);

        this.updateTryOnButton();
    }

    removeImage() {
        this.uploadedImage = null;
        this.elements.photoPreview.src = '';
        this.elements.previewContainer.style.display = 'none';
        this.elements.uploadArea.querySelector('.upload-content').style.display = '';
        this.elements.photoInput.value = '';
        this.updateTryOnButton();
    }

    // ── Dimensions ────────────────────────────────────────────────

    renderDimensions() {
        const panel = this.elements.dimensionsPanel;
        const section = this.elements.stepDimensions;

        // Determine which category to show dimensions for
        let categoryToShow = null;
        if (this.selectedItem) {
            categoryToShow = this.selectedItem._category;
        } else if (this.selectedCategory !== 'all') {
            categoryToShow = this.selectedCategory;
        }

        if (!categoryToShow) {
            section.style.display = 'none';
            return;
        }

        const configs = this.dimConfig[categoryToShow] || [];
        if (configs.length === 0) {
            section.style.display = 'none';
            return;
        }

        section.style.display = '';

        const categoryLabels = {
            rings: '💍 Ring', necklaces: '📿 Necklace',
            bracelets: '⌚ Bracelet', earrings: '✨ Earring'
        };

        if (!this.dimensions[categoryToShow]) this.dimensions[categoryToShow] = {};

        let html = '';
        configs.forEach(cfg => {
            const val = this.dimensions[categoryToShow][cfg.key] || cfg.default;
            html += `
            <div class="dim-control">
                <label>${cfg.label}</label>
                <div class="dim-value">
                    <input type="range"
                           id="dim-${categoryToShow}-${cfg.key}"
                           min="${cfg.min}" max="${cfg.max}" step="${cfg.step}"
                           value="${val}"
                           data-category="${categoryToShow}" data-key="${cfg.key}">
                    <input type="number"
                           class="dim-number"
                           id="dim-num-${categoryToShow}-${cfg.key}"
                           min="${cfg.min}" max="${cfg.max}" step="${cfg.step}"
                           value="${val}"
                           data-category="${categoryToShow}" data-key="${cfg.key}">
                    <span class="dim-unit">mm</span>
                </div>
            </div>`;
        });

        panel.innerHTML = html;

        // Bind slider ↔ number sync
        configs.forEach(cfg => {
            const slider = document.getElementById(`dim-${categoryToShow}-${cfg.key}`);
            const numberInput = document.getElementById(`dim-num-${categoryToShow}-${cfg.key}`);

            const update = (val) => {
                val = Math.max(cfg.min, Math.min(cfg.max, parseFloat(val) || cfg.default));
                if (!this.dimensions[categoryToShow]) this.dimensions[categoryToShow] = {};
                this.dimensions[categoryToShow][cfg.key] = val;
                slider.value = val;
                numberInput.value = val;
            };

            slider.addEventListener('input', (e) => update(e.target.value));
            numberInput.addEventListener('input', (e) => update(e.target.value));
        });
    }

    getSelectedFinger() {
        return 'ring';
    }

    getSelectedEar() {
        return 'both';
    }

    // ── Try-On Processing ──────────────────────────────────────

    updateTryOnButton() {
        const canProcess = this.selectedItem && this.uploadedImage;
        this.elements.btnTryon.disabled = !canProcess;
    }

    async processTryOn() {
        console.log('processTryOn called', {
            item: this.selectedItem ? { id: this.selectedItem.id, cat: this.selectedItem._category } : null,
            hasImage: !!this.uploadedImage,
        });
        if (!this.selectedItem || !this.uploadedImage) return;

        // Show loading state
        const btnText = this.elements.btnTryon.querySelector('.btn-text');
        const btnLoading = this.elements.btnTryon.querySelector('.btn-loading');
        btnText.style.display = 'none';
        btnLoading.style.display = 'inline-flex';
        this.elements.btnTryon.disabled = true;

        try {
            const item = this.selectedItem;
            const cat = item._category;

            const formData = new FormData();
            formData.append('image', this.uploadedImage);
            formData.append('category', cat);
            formData.append('jewelry_id', item.id);
            formData.append('finger', this.getSelectedFinger());
            formData.append('ear', this.getSelectedEar());
            formData.append('enable_shadow', true);
            formData.append('enable_reflection', true);

            // Append dimensions for this category
            const configs = this.dimConfig[cat] || [];
            const catDims = this.dimensions[cat] || {};
            configs.forEach(cfg => {
                const val = catDims[cfg.key];
                if (val !== undefined && val !== null) {
                    formData.append(cfg.key, val);
                }
            });

            const response = await fetch('/api/tryon', {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                const error = await response.json();
                throw new Error(error.detail || 'Try-on processing failed');
            }

            const result = await response.json();
            this.lastResult = result;
            this.showResult(result);

        } catch (error) {
            console.error('Try-on error:', error);
            this.showError(error.message);
        } finally {
            btnText.style.display = 'inline';
            btnLoading.style.display = 'none';
            this.elements.btnTryon.disabled = false;
        }
    }

    // ── Result Display ─────────────────────────────────────────

    showResult(result) {
        this.hideError();

        // Set images
        this.elements.resultOriginal.src = this.elements.photoPreview.src;
        this.elements.resultOutput.src = `/api/tryon/${result.id}/image?t=${Date.now()}`;

        // Show info
        const timeMs = result.processing_time_ms ? Math.round(result.processing_time_ms) : '?';
        this.elements.resultInfo.textContent =
            `Processing time: ${timeMs}ms | Category: ${result.jewelry_category}`;

        // Show result section
        this.elements.stepResult.style.display = 'block';
        this.elements.stepResult.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    downloadResult() {
        if (!this.lastResult) return;
        const url = `/api/tryon/${this.lastResult.id}/result?t=${Date.now()}`;
        const a = document.createElement('a');
        a.href = url;
        a.download = `tryon_${this.lastResult.id}.png`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
    }

    resetTryOn() {
        this.elements.stepResult.style.display = 'none';
        this.lastResult = null;
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    // ── Error Modal ────────────────────────────────────────────

    showError(message) {
        // Clean up any emoji prefixes for display
        const cleanMessage = message.replace(/^⚠️\s*/, '');
        this.elements.modalErrorMessage.textContent = cleanMessage;
        this.elements.errorModal.style.display = 'flex';
    }

    hideError() {
        this.elements.errorModal.style.display = 'none';
    }
}

// Initialize app when DOM is ready
let app;
document.addEventListener('DOMContentLoaded', () => {
    app = new JewelryTryOnApp();
});
