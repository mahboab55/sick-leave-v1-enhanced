document.addEventListener('DOMContentLoaded', function () {
    const fileInputs = document.querySelectorAll('input[type="file"]');
    fileInputs.forEach(input => {
        const fileNameSpan = document.createElement('span');
        fileNameSpan.className = 'file-name';
        input.parentNode.appendChild(fileNameSpan);
        input.addEventListener('change', function () {
            fileNameSpan.textContent = this.files && this.files.length > 0 ? this.files[0].name : '';
        });
    });

    const randomCodeInput = document.getElementById('random_code');
    if (randomCodeInput) {
        randomCodeInput.value = generateRandomCode();
        randomCodeInput.readOnly = true;
    }

    const timeDateInput = document.getElementById('time_date');
    if (timeDateInput) {
        timeDateInput.value = generateFormattedDateTime();
        timeDateInput.readOnly = true;
    }

    setupMultiStepForm();
    setupImagePreview();
    setupDateConversion();
    setupTranslationButtons();
});

function setupMultiStepForm() {
    const nextButtons = document.querySelectorAll('.btn-next');
    const prevButtons = document.querySelectorAll('.btn-prev');
    const formSteps = document.querySelectorAll('.form-step');
    const stepIndicators = document.querySelectorAll('.step');

    nextButtons.forEach((button, index) => {
        button.addEventListener('click', function (e) {
            e.preventDefault();
            const currentStep = formSteps[index];
            const inputs = currentStep.querySelectorAll('input[required], select[required], textarea[required]');
            let isValid = true;
            inputs.forEach(input => {
                if (!input.value.trim()) {
                    isValid = false;
                    input.classList.add('is-invalid');
                } else {
                    input.classList.remove('is-invalid');
                }
            });
            if (isValid && formSteps[index + 1]) {
                formSteps[index].style.display = 'none';
                formSteps[index + 1].style.display = 'block';
                stepIndicators[index].classList.remove('active');
                stepIndicators[index].classList.add('completed');
                stepIndicators[index + 1].classList.add('active');
            }
        });
    });

    prevButtons.forEach(button => {
        button.addEventListener('click', function (e) {
            e.preventDefault();
            const currentStepIndex = parseInt(button.getAttribute('data-step'), 10) - 1;
            if (formSteps[currentStepIndex - 1]) {
                formSteps[currentStepIndex].style.display = 'none';
                formSteps[currentStepIndex - 1].style.display = 'block';
                stepIndicators[currentStepIndex].classList.remove('active');
                stepIndicators[currentStepIndex - 1].classList.remove('completed');
                stepIndicators[currentStepIndex - 1].classList.add('active');
            }
        });
    });
}

function setupImagePreview() {
    const imageInput = document.getElementById('image');
    const imagePreview = document.getElementById('image-preview');
    if (imageInput && imagePreview) {
        imageInput.addEventListener('change', function () {
            if (this.files && this.files[0]) {
                const reader = new FileReader();
                reader.onload = e => {
                    imagePreview.src = e.target.result;
                    imagePreview.style.display = 'block';
                };
                reader.readAsDataURL(this.files[0]);
            }
        });
    }
}

function setupDateConversion() {
    document.querySelectorAll('.btn-convert-date').forEach(button => {
        button.addEventListener('click', async function () {
            await convertDate(button);
        });
    });

    const pairs = [
        ['admission_date', 'hijri', 'admission_date_en'],
        ['admission_date_en', 'gregorian', 'admission_date'],
        ['discharge_date', 'hijri', 'discharge_date_en'],
        ['discharge_date_en', 'gregorian', 'discharge_date'],
        ['issue_date', 'gregorian', 'issue_date_hijri'],
        ['issue_date_hijri', 'hijri', 'issue_date']
    ];
    pairs.forEach(([sourceId, calendar, targetId]) => {
        const source = document.getElementById(sourceId);
        if (source) {
            source.addEventListener('blur', () => {
                if (source.value.trim()) convertDateByIds(sourceId, targetId, calendar, false);
            });
        }
    });
}

async function convertDate(button) {
    await convertDateByIds(button.dataset.source, button.dataset.target, button.dataset.sourceCalendar, true, button);
}

async function convertDateByIds(sourceId, targetId, sourceCalendar, showErrors = true, button = null) {
    const sourceInput = document.getElementById(sourceId);
    const targetInput = document.getElementById(targetId);
    if (!sourceInput || !targetInput || !sourceInput.value.trim()) return;

    const originalText = button ? button.textContent : null;
    if (button) {
        button.disabled = true;
        button.textContent = 'جارٍ...';
    }

    try {
        const response = await fetch('/api/convert-date', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ date: sourceInput.value.trim(), source: sourceCalendar })
        });
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || 'تعذر تحويل التاريخ');
        targetInput.value = sourceCalendar === 'hijri' ? data.gregorian : data.hijri;
        sourceInput.classList.remove('is-invalid');
        targetInput.classList.remove('is-invalid');
    } catch (error) {
        sourceInput.classList.add('is-invalid');
        if (showErrors) alert(error.message);
    } finally {
        if (button) {
            button.disabled = false;
            button.textContent = originalText;
        }
    }
}

function setupTranslationButtons() {
    document.querySelectorAll('.btn-translate').forEach(button => {
        button.addEventListener('click', async function () {
            const sourceInput = document.getElementById(button.dataset.source);
            const targetInput = document.getElementById(button.dataset.target);
            if (!sourceInput || !targetInput || !sourceInput.value.trim()) {
                alert('يرجى إدخال النص العربي أولًا.');
                return;
            }
            const originalText = button.textContent;
            button.disabled = true;
            button.textContent = 'جارٍ الترجمة...';
            try {
                const response = await fetch('/api/translate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ text: sourceInput.value.trim(), field: button.dataset.field || '' })
                });
                const data = await response.json();
                if (!response.ok || !data.ok) throw new Error(data.error || 'تعذرت الترجمة');
                targetInput.value = data.translation;
                targetInput.classList.remove('is-invalid');
            } catch (error) {
                alert(error.message);
            } finally {
                button.disabled = false;
                button.textContent = originalText;
            }
        });
    });
}

function generateRandomCode() {
    let numbers = '';
    for (let i = 0; i < 11; i++) numbers += Math.floor(Math.random() * 10);
    return 'PSL' + numbers;
}

function generateFormattedDateTime() {
    const now = new Date();
    const days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    const months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    const dayName = days[now.getDay()];
    const monthName = months[now.getMonth()];
    let hours = now.getHours();
    const ampm = hours >= 12 ? 'PM' : 'AM';
    hours = hours % 12 || 12;
    const minutes = now.getMinutes() < 10 ? '0' + now.getMinutes() : now.getMinutes();
    return `${hours}:${minutes}${ampm} - ${dayName}, ${now.getDate()} ${monthName} ${now.getFullYear()}`;
}
