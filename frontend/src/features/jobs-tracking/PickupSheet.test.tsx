import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { fakeJobsApi, job } from '../../test/jobsFixtures';
import { JobsApiContext, type JobsApi } from './jobsApi';
import { PickupSheet } from './PickupSheet';

function renderSheet(api: JobsApi, onDone = vi.fn()) {
  render(
    <JobsApiContext.Provider value={api}>
      <PickupSheet job={job()} onDone={onDone} onBack={() => undefined} />
    </JobsApiContext.Provider>,
  );
  return onDone;
}

const ITEMS = ['looksOk', 'smellsOk', 'containersClean', 'dietsApart', 'fssaiLabel'];

async function answerAll(no: string[] = []) {
  const radios = screen.getAllByRole('radio');
  for (const [i, k] of ITEMS.entries()) await userEvent.click(radios[2 * i + (no.includes(k) ? 1 : 0)]!);
  await userEvent.selectOptions(screen.getByLabelText('How is it kept now?'), 'HOT');
}

beforeEach(async () => {
  await changeLanguage('en');
});

it('asks every question before the Decision', async () => {
  renderSheet(fakeJobsApi());
  expect(screen.getByText(/Answer every question/)).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'I accept' })).not.toBeInTheDocument();
});

it('a "No" shows Caution with its Reason and the Volunteer can still accept', async () => {
  const api = fakeJobsApi();
  const done = renderSheet(api);
  await answerAll(['smellsOk']);
  expect(screen.getByRole('note')).toHaveTextContent('Food does not smell OK');
  await userEvent.clear(screen.getByLabelText('Plates you are taking'));
  await userEvent.type(screen.getByLabelText('Plates you are taking'), '35');
  await userEvent.click(screen.getByRole('button', { name: 'I accept' }));
  expect(api.pickup).toHaveBeenCalledWith('j1', {
    decision: 'ACCEPT',
    checklist: { looksOk: true, smellsOk: false, containersClean: true, dietsApart: true, fssaiLabel: true },
    holdingState: 'HOT',
    platesActual: 35,
  });
  expect(done).toHaveBeenCalled();
});

it('rejects at pickup with a Reason', async () => {
  const api = fakeJobsApi();
  renderSheet(api);
  await answerAll();
  await userEvent.click(screen.getByRole('button', { name: 'I reject' }));
  await userEvent.click(screen.getByRole('radio', { name: 'Too little time left' }));
  await userEvent.click(screen.getByRole('button', { name: 'Reject with this Reason' }));
  expect(api.pickup).toHaveBeenCalledWith('j1', expect.objectContaining({ decision: 'REJECT', holdingState: 'HOT' }));
});
