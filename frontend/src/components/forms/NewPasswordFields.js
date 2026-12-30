import InputField from './InputField'
import { PASSWORD_HINT, PASSWORD_RULES } from '@/utils/constants'

/** A new password and its repeat. form: from useForm, with the fields password and confirm */
export default function NewPasswordFields({ form }) {
  const {
    register,
    getValues,
    formState: { errors },
  } = form

  return (
    <>
      <InputField
        label="New password"
        type="password"
        autoComplete="new-password"
        hint={PASSWORD_HINT}
        error={errors.password?.message}
        {...register('password', { required: 'Password is required', ...PASSWORD_RULES })}
      />
      <InputField
        label="Repeat new password"
        type="password"
        autoComplete="new-password"
        error={errors.confirm?.message}
        {...register('confirm', {
          required: 'Repeat the new password',
          validate: (value) => value === getValues('password') || 'Passwords do not match',
        })}
      />
    </>
  )
}
