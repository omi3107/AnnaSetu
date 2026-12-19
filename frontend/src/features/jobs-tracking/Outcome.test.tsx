import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { vi } from 'vitest';
import { changeLanguage } from '../../i18n';
import { fakeJobsApi, job } from '../../test/jobsFixtures';
import { type JobsApi, JobsApiContext } from './jobsApi';
import { OutcomeCard } from './OutcomeCard';

const delivered = job({ state: 'DELIVERED', platesDelivered: 38, siteOutcome: 'NOT_RECORDED' });

function renderCard(api: JobsApi, j = delivered, changed = vi.fn()) {
  render(
    <JobsApiContext.Provider value={api}>
      <OutcomeCard job={j} onChanged={changed} />
    </JobsApiContext.Provider>,
  );
  return changed;
}

beforeEach(async () => {
  await changeLanguage('en');
});

it('asks for the outcome after Delivery and saves All served', async () => {
  const api = fakeJobsApi();
  const changed = renderCard(api);
  expect(screen.getByText(/38 Plates delivered\. Record this now or later/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'All served' }));
  await userEvent.click(screen.getByRole('button', { name: 'Save outcome' }));
  await waitFor(() => expect(api.siteOutcome).toHaveBeenCalledWith('j1', { outcome: 'SERVED' }));
  expect(changed).toHaveBeenCalled();
});

it('partly served needs a count below the total and a Reason', async () => {
  const api = fakeJobsApi();
  renderCard(api);
  await userEvent.click(screen.getByRole('button', { name: 'Partly served' }));
  const save = screen.getByRole('button', { name: 'Save outcome' });
  expect(save).toBeDisabled();
  const count = screen.getByLabelText('How many Plates were served?');
  await userEvent.clear(count);
  await userEvent.type(count, '30');
  await userEvent.type(screen.getByLabelText('Reason'), 'Fewer came');
  await userEvent.click(save);
  expect(api.siteOutcome).toHaveBeenCalledWith('j1', { outcome: 'PARTLY_SERVED', platesServed: 30, reason: 'Fewer came' });
});

it('discarded needs a Reason', async () => {
  const api = fakeJobsApi();
  renderCard(api);
  await userEvent.click(screen.getByRole('button', { name: 'Discarded' }));
  expect(screen.getByRole('button', { name: 'Save outcome' })).toBeDisabled();
});

it('shows a summary once recorded', () => {
  renderCard(fakeJobsApi(), job({ state: 'DELIVERED', siteOutcome: 'SERVED', platesServed: 38 }));
  expect(screen.getByRole('status')).toHaveTextContent('Served: 38 Plates');
  expect(screen.queryByRole('button', { name: 'Save outcome' })).not.toBeInTheDocument();
});

it('shows nothing before Delivery', () => {
  renderCard(fakeJobsApi(), job({ state: 'HANDED_OVER' }));
  expect(screen.queryByRole('region')).not.toBeInTheDocument();
});

it('hides Partly served when only 1 Plate was delivered', () => {
  renderCard(fakeJobsApi(), job({ state: 'DELIVERED', platesDelivered: 1, siteOutcome: 'NOT_RECORDED' }));
  expect(screen.queryByRole('button', { name: 'Partly served' })).not.toBeInTheDocument();
});
