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

const SPLIT = { dishIds: ['k1'], dishNames: { k1: 'Kheer' }, myRatios: { k1: 0.75 }, doneBy: null };

it('first Volunteer sees split instructions and uploads Split Proof', async () => {
  const api = fakeJobsApi();
  const recorded = vi.fn();
  render(
    <JobsApiContext.Provider value={api}>
      <PickupSheet job={job({ split: { ...SPLIT, duty: true } })} onDone={() => undefined} onBack={() => undefined} onSplitRecorded={recorded} />
    </JobsApiContext.Provider>,
  );
  expect(screen.getByText(/Kheer: your part 75 %/)).toBeInTheDocument();
  expect(screen.getByText('Record Split Proof before you accept the food.')).toBeInTheDocument();
  const file = new File(['x'], 'p.jpg', { type: 'image/jpeg' });
  await userEvent.upload(screen.getByLabelText('Take Split Proof photo'), file);
  expect(api.uploadPhoto).toHaveBeenCalledWith('j1', 'SPLIT_PROOF', file);
  expect(api.splitProof).toHaveBeenCalledWith('j1', { photoKey: 'jobs/j1/SPLIT_PROOF/p.jpg' });
  expect(await screen.findByText('Split Proof recorded.')).toBeInTheDocument();
  expect(recorded).toHaveBeenCalled();
});

it('camera failure sends a Reason instead', async () => {
  const api = fakeJobsApi();
  renderSheet({ ...api });
  // no split on the default job: nothing shown
  expect(screen.queryByText(/divide the dish/)).not.toBeInTheDocument();
  const api2 = fakeJobsApi();
  render(
    <JobsApiContext.Provider value={api2}>
      <PickupSheet job={job({ split: { ...SPLIT, duty: true } })} onDone={() => undefined} onBack={() => undefined} />
    </JobsApiContext.Provider>,
  );
  await userEvent.click(screen.getByRole('button', { name: "Can't take photo" }));
  await userEvent.type(screen.getByLabelText("Why can't you take a photo?"), 'Camera broken');
  await userEvent.click(screen.getByRole('button', { name: 'Send Reason' }));
  expect(api2.splitProof).toHaveBeenCalledWith('j1', { cannotPhotograph: 'Camera broken' });
});

it('later Volunteer sees the proof and their part', () => {
  render(
    <JobsApiContext.Provider value={fakeJobsApi()}>
      <PickupSheet
        job={job({ split: { ...SPLIT, myRatios: { k1: 0.25 }, duty: false, doneBy: 'j0', proofUrl: 'https://get/p.jpg' } })}
        onDone={() => undefined}
        onBack={() => undefined}
      />
    </JobsApiContext.Provider>,
  );
  expect(screen.getByText(/Already divided.*Kheer: your part 25 %/)).toBeInTheDocument();
  expect(screen.getByAltText('Split Proof photo')).toHaveAttribute('src', 'https://get/p.jpg');
});
