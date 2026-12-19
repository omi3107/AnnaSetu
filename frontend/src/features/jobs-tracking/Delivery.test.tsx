import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { fakeAuth } from '../../test/fakeAuth';
import { fakeJobsApi, job } from '../../test/jobsFixtures';
import { AuthContext } from '../accounts-roles';
import { DeliveryCard } from './DeliveryCard';
import { HandoverStep } from './HandoverStep';
import { JobsPage } from './JobsPage';
import { type JobsApi, JobsApiContext } from './jobsApi';

vi.mock('./LiveMap', () => ({ LiveMap: () => <div data-testid="map" /> }));

function withApi(api: JobsApi, ui: React.ReactNode) {
  return render(<JobsApiContext.Provider value={api}>{ui}</JobsApiContext.Provider>);
}

beforeEach(async () => {
  await changeLanguage('en');
});

const picked = job({ state: 'PICKED_UP', leg: 'DELIVERY', platesActual: 35 });

it('Volunteer hands over with a photo', async () => {
  const api = fakeJobsApi({ uploadPhoto: vi.fn(async () => 'jobs/j1/HANDOVER/p.jpg') });
  const done = vi.fn();
  withApi(api, <HandoverStep job={picked} onDone={done} />);
  expect(screen.getByText(/Give 35 Plates/)).toBeInTheDocument();
  const file = new File(['x'], 'p.jpg', { type: 'image/jpeg' });
  await userEvent.upload(screen.getByLabelText('Take Hand-over photo'), file);
  await waitFor(() => expect(api.handover).toHaveBeenCalledWith('j1', { photoKey: 'jobs/j1/HANDOVER/p.jpg' }));
  expect(api.uploadPhoto).toHaveBeenCalledWith('j1', 'HANDOVER', file);
  expect(done).toHaveBeenCalled();
});

it("Volunteer can hand over without a photo, with a Reason", async () => {
  const api = fakeJobsApi();
  withApi(api, <HandoverStep job={picked} onDone={vi.fn()} />);
  await userEvent.click(screen.getByRole('button', { name: "Can't take photo" }));
  await userEvent.type(screen.getByLabelText("Why can't you take a photo?"), 'Camera broke');
  await userEvent.click(screen.getByRole('button', { name: 'Send Reason' }));
  expect(api.handover).toHaveBeenCalledWith('j1', { cannotPhotograph: 'Camera broke' });
});

it('Volunteer discards in transit only with a Reason', async () => {
  const api = fakeJobsApi();
  withApi(api, <HandoverStep job={picked} onDone={vi.fn()} />);
  await userEvent.click(screen.getByRole('button', { name: 'Discard the food' }));
  const confirm = screen.getByRole('button', { name: 'Discard with this Reason' });
  expect(confirm).toBeDisabled();
  await userEvent.type(screen.getByLabelText('Why must the food be discarded?'), 'Spilled');
  await userEvent.click(confirm);
  expect(api.discard).toHaveBeenCalledWith('j1', 'Spilled');
});

it('Site In-charge sees the Hand-over photo and confirms Delivery', async () => {
  const api = fakeJobsApi();
  const changed = vi.fn();
  const handed = job({ state: 'HANDED_OVER', platesActual: 35, handoverPhotoUrl: 'https://get/p.jpg' });
  withApi(api, <DeliveryCard job={handed} onChanged={changed} />);
  expect(screen.getByRole('img', { name: 'Hand-over photo' })).toHaveAttribute('src', 'https://get/p.jpg');
  expect(screen.getByText('35 Plates')).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'I accept' }));
  await waitFor(() => expect(api.confirmDelivery).toHaveBeenCalledWith('j1', expect.objectContaining({})));
  expect(changed).toHaveBeenCalled();
});

it('Delivery card shows nothing before Hand-over', () => {
  const { container } = withApi(fakeJobsApi(), <DeliveryCard job={picked} onChanged={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});

it('Site Jobs page shows the Delivery Decision for a Handed Over Job', async () => {
  const api = fakeJobsApi({ siteJobs: vi.fn(async () => [job({ state: 'HANDED_OVER' })]) });
  render(
    <AuthContext.Provider value={fakeAuth({ activeRole: { role: 'SITE_INCHARGE', scopeId: 'S1' } })}>
      <JobsApiContext.Provider value={api}>
        <JobsPage />
      </JobsApiContext.Provider>
    </AuthContext.Provider>,
  );
  expect(await screen.findByRole('region', { name: 'Confirm Delivery' })).toBeInTheDocument();
});
