const info = document.querySelector('#info');

async function loadSchema() {
    const response = await fetch('/api/model-schema');

    if (!response.ok) {
        throw Error('Model unavailable');
    }

    return await response.json();
}

// Information page
if (info) {
    const race = document.querySelector('#race');
    const modelStatus = document.querySelector('#model-status');

    loadSchema().then(schema => {
        const options = schema.categorical_options.Race_Ethnicity;

        options.forEach(value => {
            const option = document.createElement('option');
            option.value = value;
            option.textContent = value;
            race.appendChild(option);
        });

    }).catch(() => {
        modelStatus.textContent =
            'Model unavailable. Sensor measurement is still available.';
    });

    info.addEventListener('submit', e => {
        e.preventDefault();

        sessionStorage.setItem(
            'hpInfo',
            JSON.stringify(
                Object.fromEntries(new FormData(info))
            )
        );

        location.href = '/measurement';
    });
}

// Machine learning prediction
async function showPrediction(person, bpm) {
    const panel = document.querySelector('#prediction');
    const label = document.querySelector('#prediction-label');
    const probability = document.querySelector('#prediction-probability');
    const message = document.querySelector('#prediction-message');

    panel.hidden = false;
    label.textContent = '—';
    probability.textContent = '';
    message.textContent = 'Analyzing...';

    try {
        if (!person.race) {
            throw Error(
                'Select ethnicity to enable model assessment.'
            );
        }

        const schema = await loadSchema();
        const age = Number(person.age);
        const ageSpec = schema.numeric_inputs.Age_Years;

        if (!Number.isFinite(age) ||
            age < ageSpec.min ||
            age > ageSpec.max) {
            throw Error(
                'Age is outside the supported model range.'
            );
        }

        const values = {
            Age_Years: age,
            Sex: person.gender,
            Race_Ethnicity: person.race,
            BMI: person.bmi ? Number(person.bmi) : null,
            Pulse_BPM: null
        };

        const response = await fetch('/api/predict', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(values)
        });

        const result = await response.json();

        if (!response.ok) {
            throw Error(
                result.errors?.join(' ') ||
                result.error ||
                'Prediction unavailable'
            );
        }

        label.textContent = result.label === 1
            ? 'Higher estimated likelihood'
            : 'Lower estimated likelihood';

        probability.textContent =
            'Model probability: ' +
            (result.probability * 100).toFixed(1) + '%';

        message.textContent =
            'Educational estimate based on profile information. ' +
            'Sensor pulse is displayed separately until validated ' +
            'for model use. This is not a diagnosis.';

    } catch (e) {
        label.textContent = 'Assessment unavailable';
        message.textContent = e.message;
    }
}

// Measurement page
const start = document.querySelector('#start');

if (start) {
    let person = {};

    try {
        person = JSON.parse(
            sessionStorage.getItem('hpInfo') || '{}'
        );
    } catch {}

    if (person.name) {
        document.querySelector('#greeting').textContent =
            `Welcome, ${person.name}. Check your vital signs.`;
    }

    const status = document.querySelector('#status');
    const assessment = document.querySelector('#assessment');

    const sleep = ms =>
        new Promise(resolve => setTimeout(resolve, ms));

    start.addEventListener('click', async () => {

        start.disabled = true;
        status.textContent = 'Connecting…';

        try {
            let response = await fetch('/api/start', {
                method: 'POST'
            });

            let data = await response.json();

            if (!response.ok) {
                throw Error(data.error || 'Connection failed');
            }

            status.textContent =
                'Place your finger on the sensor.';

            const deadline = Date.now() + 90000;

            while (Date.now() < deadline) {

                await sleep(500);

                response = await fetch('/api/reading', {
                    cache: 'no-store'
                });

                data = await response.json();

                if (data.state === 'error') {
                    throw Error(data.message);
                }

                if (data.state === 'done') {

                    document.querySelector('#bpm').textContent =
                        Math.round(data.bpm);

                    document.querySelector('#spo2').textContent =
                        Math.round(data.spo2);

                    status.textContent =
                        'Measurement completed. You may remove your finger.';

                    assessment.hidden = false;

                    const adult = Number(person.age) >= 18;

                    let message;
                    let cls;

                    if (
                        data.spo2 <= 92 ||
                        data.bpm < 40 ||
                        data.bpm > 130
                    ) {
                        cls = 'urgent';

                        message =
                            'Reading needs prompt verification. ' +
                            'Check with a medical device and seek urgent ' +
                            'medical advice if confirmed. If you have chest ' +
                            'pain, severe breathlessness or fainting, ' +
                            'seek emergency help.';

                    } else if (!adult) {

                        cls = 'warn';

                        message =
                            'Readings recorded. Expected pulse varies ' +
                            'by age; ask a healthcare professional ' +
                            'to interpret these values.';

                    } else if (
                        data.bpm < 60 ||
                        data.bpm > 100 ||
                        data.spo2 < 95
                    ) {
                        cls = 'warn';

                        message =
                            'Outside common adult resting ranges. ' +
                            'Repeat with a validated device; ' +
                            'seek medical advice if confirmed.';

                    } else {

                        cls = 'ok';

                        message =
                            'Within common adult resting ranges. ' +
                            'This does not rule out a health problem.';
                    }

                    assessment.className = cls;

                    assessment.textContent =
                        message +
                        ' Experimental sensor readings are not medically validated.';

                    await showPrediction(person, data.bpm);

                    return;
                }

                if (data.message) {
                    status.textContent = data.message;
                }
            }

            throw Error(
                'No new measurement. Remove your finger and try again.'
            );

        } catch (e) {

            status.textContent = e.message;

        } finally {

            start.disabled = false;
        }
    });
}
