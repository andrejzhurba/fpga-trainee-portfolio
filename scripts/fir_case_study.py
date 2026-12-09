"""Measure a practical signal-cleaning case using captured, verified RTL samples."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from evidence import source_hashes
from tool_env import ROOT

FS = 4000
USEFUL_HZ = 100
INTERFERENCE_HZ = 1400
SETTLING_SAMPLES = 32


def fit_components(signal, sample_indices):
    phase = 2 * np.pi * sample_indices / FS
    basis = np.column_stack([np.sin(USEFUL_HZ * phase), np.cos(USEFUL_HZ * phase),
                             np.sin(INTERFERENCE_HZ * phase), np.cos(INTERFERENCE_HZ * phase),
                             np.ones(len(sample_indices))])
    coefficients, _, _, _ = np.linalg.lstsq(basis, signal, rcond=None)
    return np.array([np.hypot(*coefficients[:2]), np.hypot(*coefficients[2:4])])


def main():
    source = ROOT / 'artifacts' / 'data' / 'fir_samples.csv'
    report = json.loads((ROOT / 'artifacts' / 'reports' / 'tests_icarus.json').read_text())
    assert report['source_sha256'] == source_hashes(), 'RTL/tests changed: run make test first'
    fir_tests = next(case for case in report['cases'] if case['name'] == 'fir')
    assert fir_tests['tests'] == 2 and not fir_tests['failed']
    with source.open() as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 256, 'Regenerate the complete FIR trace with make test'
    n = np.array([int(row['sample']) for row in rows])
    x = np.array([int(row['input']) for row in rows])
    y = np.array([int(row['rtl_output']) for row in rows])
    reference = np.array([int(row['reference']) for row in rows])
    assert np.array_equal(y, reference), 'RTL output differs from the captured integer reference'
    # The original .025/.35 normalized test tones correspond to 100/1400 Hz
    # when interpreted at a model sample rate of 4000 accepted samples/second.
    expected_input = np.rint(10000*np.sin(2*np.pi*USEFUL_HZ*n/FS) +
                             6000*np.sin(2*np.pi*INTERFERENCE_HZ*n/FS)).astype(int)
    assert np.array_equal(x, expected_input), 'Unexpected input signal in captured trace'
    window = n >= SETTLING_SAMPLES
    before = fit_components(x[window], n[window])
    after = fit_components(y[window], n[window])
    attenuation = -20*np.log10(after/before)
    # Least-squares fitting separates the two tones even with non-integer periods.
    # Discard startup and include a DC term to absorb fixed-point rounding bias.
    assert attenuation[1] >= 20, 'Interference suppression below the case target'
    assert abs(attenuation[0]) <= .1, 'Useful signal changed by more than 0.1 dB'
    out = ROOT / 'artifacts' / 'fir_sensor'
    out.mkdir(parents=True, exist_ok=True)
    result = {'scope': 'Synthetic sensor-signal model processed by verified RTL; no ADC or FPGA board',
              'model_sample_rate_hz': FS, 'useful_frequency_hz': USEFUL_HZ,
              'interference_frequency_hz': INTERFERENCE_HZ,
              'verified_samples': len(rows), 'measured_samples': int(window.sum()),
              'discarded_startup_samples': SETTLING_SAMPLES,
              'method': 'Least-squares sine/cosine fit at both known frequencies plus DC',
              'useful_attenuation_db': float(attenuation[0]),
              'interference_attenuation_db': float(attenuation[1]),
              'input_amplitudes_q15_counts': before.tolist(),
              'output_amplitudes_q15_counts': after.tolist(),
              'bit_exact_match': True, 'acceptance': 'PASS',
              'trace_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
              'rtl_sha256': source_hashes(False)['projects/02_fir_stream/rtl/fir_stream.sv']}
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    text = ('# FIR: обработка сигнала датчика\n\n'
            'Результат получен из реальной RTL-симуляции синтетического сигнала.\n'
            '4 кГц — частота дискретизации модели сигнала; физического ADC в проекте нет.\n\n'
            '| Проверка | Требование примера | Получено |\n| --- | --- | --- |\n'
            f'| Совпадение с целочисленной моделью | Все отсчёты | {len(rows)}/{len(rows)} |\n'
            f'| Ослабление помехи 1400 Гц | ≥20 dB | {attenuation[1]:.3f} dB |\n'
            f'| Изменение полезной составляющей 100 Гц | ≤0.1 dB | {attenuation[0]:.3f} dB |\n\n'
            'Все три критерия выполнены. Это критерии учебного примера, а не числа из вакансии.\n\n'
            'Амплитуды измерены совместной least-squares аппроксимацией синусом и косинусом\n'
            f'обеих частот с DC-компонентой на {int(window.sum())} отсчётах после пропуска первых\n'
            f'{SETTLING_SAMPLES}. Результат относится к этим двум частотам и этому сигналу;\n'
            'он не обещает подавления любой помехи на 20 dB.\n\n'
            'Проверки границ signed16, reset и backpressure выполнены отдельными cocotb-тестами\n'
            'в основном наборе. Частота такта и физические тайминги платы здесь не измерялись.\n')
    (out / 'result.md').write_text(text)
    fig, axes = plt.subplots(2,1,figsize=(12.8,7.2),dpi=100)
    fig.subplots_adjust(left=.09,right=.97,top=.76,bottom=.12,hspace=.5)
    fig.suptitle('Учебный FPGA-проект: фильтрация сигнала датчика',fontsize=19,weight='bold',y=.96)
    fig.text(.09,.88,'Модель: Fs = 4 кГц, полезный сигнал 100 Гц, помеха 1400 Гц',fontsize=12)
    fig.text(.09,.82,f'Помеха: −{attenuation[1]:.2f} dB  |  полезный сигнал: −{attenuation[0]:.2f} dB  |  RTL = модель: 256/256',
             fontsize=12,color='#087655')
    shown = slice(32,192)
    axes[0].plot(n[shown]/FS*1000,x[shown]/32768,color='#286bc3',alpha=.55,label='Вход с помехой')
    axes[0].plot(n[shown]/FS*1000,y[shown]/32768,color='#087655',linewidth=2,label='Выход RTL FIR')
    axes[0].set(xlabel='Время в модели сигнала, мс',ylabel='Значение Q1.15')
    axes[0].grid(alpha=.25); axes[0].legend(loc='upper right')
    positions = np.arange(2)
    axes[1].bar(positions-.18,before/32768,.36,color='#286bc3',label='До фильтра')
    axes[1].bar(positions+.18,after/32768,.36,color='#087655',label='После фильтра')
    axes[1].set(xticks=positions,xticklabels=['100 Гц: полезный сигнал','1400 Гц: помеха'],ylabel='Амплитуда Q1.15')
    axes[1].grid(axis='y',alpha=.25); axes[1].legend(loc='upper right')
    fig.text(.09,.035,'Данные из RTL-симуляции. Без физической платы и ADC; частота Fs описывает модель входных отсчётов.',
             fontsize=9,color='#666666')
    fig.savefig(out / 'comparison.png')
    plt.close(fig)
    print(f'PASS: {len(rows)} bit-exact samples; interference attenuation {attenuation[1]:.3f} dB; '
          f'useful attenuation {attenuation[0]:.3f} dB.')


if __name__ == '__main__':
    main()
